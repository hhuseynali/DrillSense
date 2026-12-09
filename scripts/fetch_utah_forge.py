"""Fetch and audit the Utah FORGE Well 16B(78)-32 Pason 10-second drilling dataset.

Official Source:
    U.S. DOE Geothermal Data Repository (GDR) — Submission 1516
    https://gdr.openei.org/submissions/1516  (DOI: 10.15121/1998591)

Usage:
    # 1. Inspect available Pason resources and sizes on GDR Submission 1516
    python scripts/fetch_utah_forge.py --inspect-only

    # 2. Download 10-sec Pason data, convert to SI Parquet (8 GB RAM safe), and run Week 1 audit
    python scripts/fetch_utah_forge.py --max-download-mb 350
"""

from __future__ import annotations

import argparse
import html
import re
import shutil
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_processing.audit import format_audit_markdown, run_data_audit
from src.data_processing.cleaning import chronological_split, clean_drilling_timeseries
from src.data_processing.loader import convert_csv_to_parquet, load_drillsense_parquet
from src.operational_states.classifier import (
    classify_operational_states,
    summarize_operational_states,
)
from src.physics.features import PhysicsResidualModel, engineer_physics_features

GDR_SUBMISSION_URL = "https://gdr.openei.org/submissions/1516"


def discover_gdr_pason_links(submission_url: str = GDR_SUBMISSION_URL) -> list[tuple[str, str]]:
    """Scrape direct resource links from GDR Submission 1516 HTML page."""
    req = urllib.request.Request(
        submission_url,
        headers={"User-Agent": "DrillSense-Research-Week1/0.1 (+https://github.com/hhuseynali/DrillSense)"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        page_html = resp.read().decode("utf-8", errors="replace")

    # Match <a href="...">label</a> patterns pointing to /files/ or S3/GDR downloads
    pattern = re.compile(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
    results: list[tuple[str, str]] = []
    seen: set[str] = set()
    for href, raw_label in pattern.findall(page_html):
        href_clean = html.unescape(href.strip())
        label_clean = re.sub(r"<[^>]+>", "", html.unescape(raw_label)).strip()
        if href_clean.startswith("/"):
            href_clean = "https://gdr.openei.org" + href_clean
        href_clean = urllib.parse.quote(href_clean, safe=":/?&=%#+")
        is_data_link = "/files/1516/" in href_clean.lower()
        if is_data_link and href_clean.startswith("http") and href_clean not in seen:
            seen.add(href_clean)
            results.append((label_clean or Path(href_clean).name, href_clean))
    return results


def probe_remote_file(url: str) -> tuple[int | None, str, str]:
    """Return (content_length_bytes, content_type, final_url) via HEAD/GET Range probe."""
    req = urllib.request.Request(
        url,
        method="HEAD",
        headers={"User-Agent": "DrillSense-Research-Week1/0.1"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            cl = resp.headers.get("Content-Length")
            ct = resp.headers.get("Content-Type", "")
            return (int(cl) if cl and cl.isdigit() else None, ct, resp.geturl())
    except Exception:
        req_get = urllib.request.Request(
            url,
            headers={"User-Agent": "DrillSense-Research-Week1/0.1", "Range": "bytes=0-0"},
        )
        with urllib.request.urlopen(req_get, timeout=30) as resp:
            cr = resp.headers.get("Content-Range", "")
            total = int(cr.split("/")[-1]) if "/" in cr and cr.split("/")[-1].isdigit() else None
            if total is None:
                cl = resp.headers.get("Content-Length")
                total = int(cl) if cl and cl.isdigit() else None
            return (total, resp.headers.get("Content-Type", ""), resp.geturl())


def stream_download(url: str, dest: Path, max_mb: float) -> Path:
    """Download a remote file in 1 MB chunks while enforcing a size cap."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "DrillSense-Research-Week1/0.1"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        cl = resp.headers.get("Content-Length")
        if cl and cl.isdigit():
            mb = int(cl) / (1024 * 1024)
            if mb > max_mb:
                raise RuntimeError(
                    f"Remote file is {mb:.1f} MB, exceeding --max-download-mb={max_mb:.1f} MB."
                )
        downloaded = 0
        with open(dest, "wb") as f:
            while True:
                buf = resp.read(1024 * 1024)
                if not buf:
                    break
                downloaded += len(buf)
                if (downloaded / (1024 * 1024)) > max_mb:
                    raise RuntimeError(f"Aborted download exceeding {max_mb:.1f} MB cap.")
                f.write(buf)
    return dest


def extract_10sec_csv_from_zip(zip_path: Path, raw_dir: Path) -> Path:
    """Locate and extract the 10-second Pason time-series CSV from Pason Data.zip."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        csv_entries = [info for info in zf.infolist() if not info.is_dir() and info.filename.lower().endswith(".csv")]
        if not csv_entries:
            raise RuntimeError(f"No .csv files found inside {zip_path.name}.")

        # Prioritize filenames mentioning '10' / 'sec' / 'drilling', else largest CSV
        scored = sorted(
            csv_entries,
            key=lambda info: (
                "10" in info.filename.lower() and "sec" in info.filename.lower(),
                "10" in info.filename.lower(),
                info.file_size,
            ),
            reverse=True,
        )
        chosen = scored[0]
        target_path = raw_dir / "utah_forge_16B_pason_10s.csv"
        with zf.open(chosen, "r") as src, open(target_path, "wb") as dst:
            shutil.copyfileobj(src, dst, length=1024 * 1024)
        print(f"Extracted '{chosen.filename}' ({chosen.file_size / (1024*1024):.2f} MB) -> {target_path}")
        return target_path


def run_week1_pipeline_on_csv(csv_path: Path, bit_diameter_in: float = 8.75) -> None:
    """Convert raw Pason CSV -> SI Parquet, run data audit, states & MSE summary."""
    parquet_path = PROJECT_ROOT / "data" / "processed" / "utah_forge_16B_si.parquet"
    print(f"Converting {csv_path.name} -> {parquet_path} (selective 8GB-RAM chunked streaming)...")
    convert_csv_to_parquet(
        csv_path=csv_path,
        parquet_path=parquet_path,
        chunksize=100_000,
        normalize_si=True,
        default_bit_diameter_in=bit_diameter_in,
    )

    df = load_drillsense_parquet(parquet_path)
    raw_audit = run_data_audit(df)

    cleaned = clean_drilling_timeseries(df, max_interp_gap_sec=30.0)
    cleaned = classify_operational_states(cleaned)
    cleaned = engineer_physics_features(cleaned, rolling_window=18)

    train_df, val_df, test_df = chronological_split(cleaned, 0.70, 0.15)
    phys = PhysicsResidualModel().fit(train_df)
    cleaned = phys.transform(cleaned)

    enriched_parquet = PROJECT_ROOT / "data" / "processed" / "utah_forge_16B_week1_enriched.parquet"
    cleaned.to_parquet(enriched_parquet, index=False, compression="snappy")

    clean_audit = run_data_audit(cleaned)
    state_summary = summarize_operational_states(cleaned)

    reports_dir = PROJECT_ROOT / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    report_path = reports_dir / "week1_data_audit.md"

    md = format_audit_markdown(clean_audit, dataset_label="Utah FORGE Well 16B(78)-32 (SI Cleaned & Enriched)")
    md += "\n## 3. Operational State Distribution\n\n"
    md += "| Operational State | Sample Count | Share (%) | Estimated Duration (hrs) |\n"
    md += "|---|---:|---:|---:|\n"
    for _, r in state_summary.iterrows():
        md += f"| `{r['operational_state']}` | {int(r['sample_count']):,} | {r['share_pct']:.2f}% | {r['duration_hours']:.2f} |\n"

    md += (
        "\n## 4. Leak-Free Chronological Split\n\n"
        f"- **Train (70%):** `{len(train_df):,}` rows (`{train_df['timestamp'].min()}` -> `{train_df['timestamp'].max()}`)\n"
        f"- **Validation (15%):** `{len(val_df):,}` rows (`{val_df['timestamp'].min()}` -> `{val_df['timestamp'].max()}`)\n"
        f"- **Test (15%):** `{len(test_df):,}` rows (`{test_df['timestamp'].min()}` -> `{test_df['timestamp'].max()}`)\n"
        f"- **Raw Selective Load Audit Rows:** `{raw_audit.n_rows:,}` rows (`{raw_audit.memory_mb:.2f} MB` in RAM)\n"
    )
    report_path.write_text(md, encoding="utf-8")
    print(f"Saved Week 1 audit report -> {report_path}")
    print(f"Saved enriched SI Parquet -> {enriched_parquet}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Utah FORGE 16B(78)-32 Week 1 fetcher & auditor")
    parser.add_argument("--inspect-only", action="store_true", help="Only list remote GDR Pason links & sizes")
    parser.add_argument("--download-only", action="store_true", help="Only download 16B_Pason.zip to data/raw/")
    parser.add_argument("--local-zip", type=str, default=None, help="Extract 10s CSV from local zip and run audit")
    parser.add_argument("--local-csv", type=str, default=None, help="Run directly on an existing local Pason CSV")
    parser.add_argument("--max-download-mb", type=float, default=350.0, help="Safety cap in MB for remote download")
    parser.add_argument("--bit-diameter-in", type=float, default=8.75, help="Nominal bit diameter in inches")
    args = parser.parse_args()

    raw_dir = PROJECT_ROOT / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    if args.local_csv:
        run_week1_pipeline_on_csv(Path(args.local_csv), bit_diameter_in=args.bit_diameter_in)
        return

    if args.local_zip:
        csv_path = extract_10sec_csv_from_zip(Path(args.local_zip), raw_dir)
        run_week1_pipeline_on_csv(csv_path, bit_diameter_in=args.bit_diameter_in)
        return

    links = discover_gdr_pason_links()
    print(f"Discovered {len(links)} candidate resource links on {GDR_SUBMISSION_URL}:")
    pason_target: tuple[str, str, int | None] | None = None
    for label, url in links:
        try:
            size_b, ctype, final_url = probe_remote_file(url)
            size_str = f"{size_b / (1024*1024):.2f} MB" if size_b else "unknown size"
            print(f"  - {label}: {size_str} [{ctype}] -> {final_url}")
            if "pason" in label.lower() or "pason" in final_url.lower():
                if pason_target is None:
                    pason_target = (label, final_url, size_b)
        except Exception as exc:
            print(f"  - {label}: probe failed ({exc}) -> {url}")

    if args.inspect_only:
        return

    if pason_target is None:
        raise RuntimeError("Could not automatically locate Pason Data link on GDR Submission 1516.")

    label, target_url, _ = pason_target
    is_zip = target_url.lower().endswith(".zip") or "zip" in label.lower()
    dl_dest = raw_dir / ("16B_Pason.zip" if is_zip else "utah_forge_16B_pason_10s.csv")
    if not dl_dest.exists():
        print(f"Downloading '{label}' from {target_url} -> {dl_dest} ...")
        stream_download(target_url, dl_dest, max_mb=args.max_download_mb)
        print(f"Download complete: {dl_dest} ({dl_dest.stat().st_size / (1024*1024):.2f} MB)")

    if args.download_only:
        return

    csv_path = extract_10sec_csv_from_zip(dl_dest, raw_dir) if dl_dest.suffix.lower() == ".zip" else dl_dest
    run_week1_pipeline_on_csv(csv_path, bit_diameter_in=args.bit_diameter_in)


if __name__ == "__main__":
    main()
