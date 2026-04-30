"""
MASTER PIPELINE — Run Everything End-to-End
=============================================
This is the single command to run the entire analysis pipeline.
Usage: python run_pipeline.py
"""
import subprocess, sys, os, time
from datetime import datetime

SCRIPTS = [
    ("01_load_data.py",        "Loading CSV data into SQLite"),
    ("02_clean_data.py",       "Cleaning & validating data"),
    ("03_data_quality.py",     "Running data quality checks"),
    ("04_leakage_detection.py","Detecting revenue leakage"),
    ("05_advanced_analysis.py","Running ML & segmentation analysis"),
    ("06_generate_charts.py",  "Generating visualization charts"),
    ("07_generate_report.py",  "Generating decision memo"),
    ("08_export_excel.py",     "Exporting to Excel workbook"),
]

def run_pipeline():
    start = time.time()
    base = os.path.dirname(os.path.abspath(__file__))
    scripts_dir = os.path.join(base, "scripts")
    
    print("=" * 60)
    print("  REVENUE LEAK DETECTION & RECOVERY SYSTEM")
    print("  AUTOMATED PIPELINE")
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    results = []
    
    for script, description in SCRIPTS:
        script_path = os.path.join(scripts_dir, script)
        print(f"\n{'=' * 60}")
        print(f"  Step: {description}")
        print(f"  File: {script}")
        print(f"{'=' * 60}")
        
        step_start = time.time()
        
        try:
            # Set UTF-8 encoding to handle Unicode chars on Windows
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            
            result = subprocess.run(
                [sys.executable, script_path],
                cwd=base,
                capture_output=False,
                text=True,
                env=env
            )
            
            elapsed = time.time() - step_start
            status = "PASS" if result.returncode == 0 else "FAIL"
            results.append((script, status, elapsed))
            
            if result.returncode != 0:
                print(f"\n  [X] {script} failed with exit code {result.returncode}")
                print("  Continuing with next step...")
                
        except Exception as e:
            elapsed = time.time() - step_start
            results.append((script, f"ERROR: {e}", elapsed))
            print(f"\n  [X] Error running {script}: {e}")
    
    total_time = time.time() - start
    
    # Summary
    print(f"\n\n{'=' * 60}")
    print("  PIPELINE EXECUTION SUMMARY")
    print(f"{'=' * 60}")
    print(f"\n  {'Script':<30} {'Status':<12} {'Time':>8}")
    print(f"  {'-' * 50}")
    for script, status, elapsed in results:
        print(f"  {script:<30} {status:<12} {elapsed:>7.1f}s")
    print(f"  {'-' * 50}")
    print(f"  {'Total':<30} {'':12} {total_time:>7.1f}s")
    
    print(f"\n  Outputs:")
    print(f"    Database:   data/olist.db")
    print(f"    Reports:    reports/")
    print(f"    Charts:     reports/charts/")
    print(f"    Dashboard:  Run 'python dashboard/app.py' to view")
    print(f"\n{'=' * 60}")


if __name__ == "__main__":
    run_pipeline()
