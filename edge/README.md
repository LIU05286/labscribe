# RDK S100 edge runtime

## 环境

```bash
cd labscribe
python -m pip install -e ".[edge]"
```

RDK S100 使用 USB 摄像头时，先通过 `v4l2-ctl --list-devices` 确认设备序号。正式实验前用 `configs/default.toml` 调整分辨率、预热帧数、抽帧阈值和 ROI 坐标，并记录 CPU 占用与温度。

## 采集

```bash
python edge/capture_runner.py \
  --config configs/default.toml \
  --out artifacts/edge-session-001 \
  --duration 600 \
  --trigger-dir runtime/triggers
```

输出：

- `frames/*.jpg`：全景关键帧。
- `frames/*__<roi>.jpg`：ROI 切片。
- `frames.jsonl`：逐帧清单，可交给 `host/ingest.py`。
- `session.json`：采集配置与会话状态。

主循环每帧都会调用 `camera.read()`，因此低频保存时不会在上传前累积旧画面。只有采样器允许保存时才执行 JPEG 编码和 ROI 裁切。

## 物理触发

GPIO 脚踏开关使用 3.3V 逻辑。先在 RDK S100 上确认 GPIO 排针定义、编号方式和 `gpiozero` 支持的后端，再接线；禁止把 5V 信号直接送入 GPIO。

```bash
python edge/gpio_trigger.py --pin 17 --trigger-dir runtime/triggers
```

没有硬件时，可模拟一次高优标记：

```bash
python edge/simulate_trigger.py --trigger-dir runtime/triggers
```

采集器每次循环会原子消费 `trigger_*.json`，触发一次高分辨率抓拍。不要把图像编码或网络请求放进 GPIO 回调。

## 后续适配

- 长时间录像：当前方案不假设专用硬件编码器，先用目标分辨率和帧率测试 H.264 CPU 软编码的占用与丢帧率，再决定是否保留完整备查录像。
- CPU 版 YOLO：必须先完成模型裁剪、精度回归和端到端 FPS 测试，且不能阻塞采集主循环。
- 板端 Whisper：用目标音频采样率和真实背景噪声测试实时因子、CPU 占用和内存；性能不足时把 ASR 留在主机端。

