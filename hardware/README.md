# Hardware workspace

机位、光学与触发硬件说明见 [../docs/hardware.md](../docs/hardware.md)。

本目录用于保存：

- `bom.csv`：采购清单与验收状态。
- `enclosure/`：3D 打印外壳的设计说明、参数和切片记录。
- `wiring/`：接线图、GPIO 引脚确认和脚踏开关测试记录。

CAD 源文件建议使用 FreeCAD `.FCStd` 或 OpenSCAD `.scad`，导出的 STL 使用 Git LFS 或发布到 Release，不直接提交大体积二进制。

