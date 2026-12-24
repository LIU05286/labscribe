"""Offline replay. Only writes into a new output directory."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parent
code = root
data = root / 'deliverables'
demo = data / 'C部分_报告核对'
sys.path[:0] = [str(code), str(code/'src')]
from host.report_video import build_report

if __name__ == '__main__':
    import os
    subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', 'tests'],
                   cwd=code, env=dict(os.environ, PYTHONPATH=str(code/'src')), check=True)
    output = Path(tempfile.mkdtemp(prefix='replay-', dir=root))
    for dual in [False, True]:
        sample = demo/'模拟双路' if dual else demo
        out = output/('dual' if dual else 'single')
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp)/'A'
            b = Path(tmp)/'B'
            for cam in ('AB' if dual else 'A'):
                src = sample/cam if dual else data/'C部分_1123视频实跑_76帧'
                dst = Path(tmp)/cam
                shutil.copytree(data/'C部分_1123视频实跑_76帧'/'frames',dst/'frames')
                shutil.copy(src/'timeline.json',dst)
            if dual:
                build_report(a, observations=sample/'A/observations.json', camera_b=b,
                             observations_b=sample/'B/observations.json', simulation=True,
                             tolerance=3, output=out, legacy=True)
            else:
                build_report(a, observations=sample/'observations.json', output=out, legacy=True)
            for name in ['lab_note.json','review.json','report.meta.json']:
                if json.loads((sample/name).read_bytes()) != json.loads((out/name).read_bytes()):
                    raise RuntimeError('Replay differs: '+name)
            sources=json.loads((out/'sources.json').read_bytes())
            for cam, row in sources.items():
                row['root']=os.path.relpath(data/'C部分_1123视频实跑_76帧',out)
            (out/'sources.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2),encoding='utf-8')
    print('PASS: single + dual',output)
