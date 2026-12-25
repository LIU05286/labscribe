"""Run the updated review UI with bundled evidence. No model calls unless explicitly configured."""
import argparse
import shutil
import sys
import tempfile
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"src"))
from labscribe.console import create_console_server
from labscribe.pipeline import PipelineOptions
from labscribe.runtime import user_data_dir
from host.report_video import build_report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--single",action="store_true")
    parser.add_argument("--model",help="Optional local Ollama vision model for writing and, with --video, visual rechecks")
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--video",type=Path,help="Original 1123 MP4 for FFmpeg rechecks")
    parser.add_argument("--build-only",action="store_true")
    parser.add_argument("--port",type=int,default=8766)
    args = parser.parse_args()
    if args.video:
        import hashlib
        with args.video.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").hexdigest() != "f62f75bfe670642796520b2f85f05aeb9297be6e152269e3889adbe08e6cf20d":
                parser.error("请使用与示例时间轴对应的原始录像")
    data = ROOT/"deliverables"
    source = data/"C部分_报告核对"
    dual = not args.single
    sample = source/"模拟双路" if dual else source
    home = user_data_dir()/"review-demo"
    home.mkdir(parents=True,exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="review-",dir=home))
    opts = PipelineOptions(source="sample.mp4",session_id=out.name,output_root=str(home),
                           provider="ollama" if args.model else "mock",model=args.model or "",
                           base_url="http://127.0.0.1:11434/v1",report_mode="atomic_review")
    opts.validate()
    opts.save()
    for cam in ("AB" if dual else "A"):
        src = sample/cam if dual else data/"C部分_1123视频实跑_76帧"
        dest = out/cam
        shutil.copytree(data/"C部分_1123视频实跑_76帧"/"frames",dest/"frames")
        shutil.copy(src/"timeline.json",dest)
    build_report(out/"A",output=out,simulation=dual,tolerance=3,
                 videos=dict.fromkeys("AB", args.video) if args.video else None,
                 recheck_limit=50 if args.video else 0,
                 model=args.model if args.video else None,base_url=opts.base_url,
                 observations=sample/"A/observations.json" if dual else sample/"observations.json",
                 camera_b=out/"B" if dual else None,
                 observations_b=sample/"B/observations.json" if dual else None)
    shutil.copy(out/"draft_report.html",out/"review.html")
    if args.build_only:
        return
    server = create_console_server(port=args.port,output_root=home,video_dir=home.parent/"demo-videos",
                                   settings_path=home.parent/"demo-settings.json")
    url = f"http://127.0.0.1:{server.server_port}/sessions/{out.name}/files/review.html"
    server.demo_url = f"/sessions/{out.name}/files/review.html"
    print(url,flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__=="__main__":
    main()
