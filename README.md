# DroneRFc-MM 全帧图像、无人机框与射频配对

本仓库整理了 **5 种机型、8 段录制、2,799 对 RF 与 RGB 样本**。其中 2,588 对按时间戳匹配，211 对仅按场次补配。原始数据见 [ScienceDB](https://doi.org/10.57760/sciencedb.j00173.00094)。衍生数据按 [CC BY-SA 4.0](DATA_LICENSE.md) 分享，代码采用 [MIT](LICENSE)。

| DJI Air 3 全帧图像 | 同一条记录的 RF 时频图 |
| :---: | :---: |
| <img src="frames/F1_00278.jpg" width="480" alt="夕阳下的 DJI Air 3，未裁剪的云台画面"> | <img src="spectra/F1_00278.png" width="300" alt="样本 F1_00278 的射频时频图"> |

示例 `F1_00278` 的图像时间比 RF 文件名时间早 16 ms。[查看 YOLO 标签](labels/F1_00278.txt) · [查看全部配对](annotations.csv)

## 下载与浏览

仓库包含处理后的图像、射频时频图、标注和脚本，数据约 3.2 GB。建议用 Git 下载完整目录。原始视频和复数 IQ 需从上方的 ScienceDB 链接获取。

```sh
git clone --depth 1 https://github.com/Star-hhy/The-processing-work-performed-on-the-image-and-RF-data-in-DroneRFc-MM.git DroneRFc-MM
cd DroneRFc-MM
```

如需检查下载是否完整，可在仓库根目录运行 `python verify_dataset.py`（Python 3.10+，无第三方依赖）。程序按 [SHA-256 清单](data.sha256) 校验 8,611 个文件，包括图像、时频图、YOLO 标签、10 份 CSV、类别表和离线查看器。浏览数据无需 Python。

双击 [index.html](index.html) 离线查看。画面保留 2048 × 1536 原始视野，JPEG 质量参数为 97，保留云台读数和日期。框是查看器叠加层，关掉“显示框”即可查看原图。整套文件没有裁剪图像，也没有把框画进训练图。

可按机型、标注状态和匹配方式筛选。用左右方向键翻页，按 F 放大定位，按 H 隐藏或显示框。右栏时频图可以放大。修改后请先点“导出完整 CSV”再关闭页面。导出得到的 annotations_reviewed.csv 由浏览器保存，当前页面的修改不会覆盖原文件。原始筛选表和 YOLO 文件不会随之自动更新。

## 选哪张表

| 表 | 行数 | 适用范围 |
| --- | ---: | --- |
| [annotations.csv](annotations.csv) | 2,799 | 每条原始 IQ 选一张有目标框的完整图像，含两个配对等级 |
| [pairs_timestamp.csv](pairs_timestamp.csv) | 2,588 | 同场次按时间最近且能定位目标，含 236 个初筛标为 review 的框 |
| [pairs_timestamp_auto.csv](pairs_timestamp_auto.csv) | 2,352 | 上一表中初筛标为 auto 的子集 |
| [pairs_same_recording.csv](pairs_same_recording.csv) | 211 | 同场次补配，单独分析，不能据此判断同步融合效果 |
| [review.csv](review.csv) | 276 | 初筛标为 review 的 236 个时间配对框和 40 个补配框 |
| [nearest.csv](nearest.csv) | 2,790 | 时间落在视频内的 IQ 对应的最近原帧，含 200 张未定位目标、2 张只有局部而被补配的原帧 |

表间有重叠。每一行的 sample_id 表示一份原始 IQ。使用表中的 rgb_image 和 rf_image 相对路径，不要按文件顺序拼接，也不要直接把 frames 目录当成训练集。所有表中的时间按 UTC+08:00 保存。

| 类别 ID | 机型 | 代码 | 时间配对 | 同场次补配 | 合计 | 初筛为 review |
| ---: | --- | --- | ---: | ---: | ---: | ---: |
| 0 | DJI Mavic 3 | A1 | 563 | 40 | 603 | 37 |
| 1 | DJI Mini 2 SE | C1 | 450 | 42 | 492 | 91 |
| 2 | DJI Mini 3 | E1 | 539 | 62 | 601 | 96 |
| 3 | DJI Air 3 | F1 | 476 | 21 | 497 | 28 |
| 4 | DJI Air 2S | G1 | 560 | 46 | 606 | 24 |

## 时间与身份

每个 IQ 文件对应 500 万个复数采样点。按文件名毫秒时间和 PTZ_meta.yaml 的起点，用视频实际显示时间戳顺序选帧，等距优先前一帧。frame_id 从 0 开始。nominal_delta_ms 是相机时间减去 IQ 文件名时间，保留正负号。iq_timestamp 是 NPZ 内的 Unix 时间戳，iq_time_delta_ms 记录它与文件名的差值。window_idx 沿用原 RF 所在的官方窗口，不代表补配帧的窗口。

- timestamp 对应 2,588 对。名义绝对时差中位数 10 ms，最大 32 ms。原数据说明给出的跨设备同步误差约 0.3 秒，不能把选帧误差当作设备同步精度。
- same_recording 对应 211 对。9 条 G1 的 IQ 早于相机开录，另有 200 张最近帧未能定位目标、2 张只露出很小局部。仅在同一个 recording 内选择未使用的可见帧，名义绝对时差为 0.304 至 10.344 秒，中位数 1.549 秒。只依据原数据的同场次与目标机型关联，未做硬件序列号验证。
- pair_reason 记录选帧依据。nearest_ 开头的字段可回查原本的最近帧，早于开录的 9 条留空。frames.csv、unmatched_iq.csv 和 fallback.csv 用于核对原始抽帧流程，其中 fallback.csv 只含开录前的 9 条。supplement 目录下的 202 张均为另外抽出的未裁剪全帧。不要把 3,001 张文件算成 3,001 对数据。

## 框与 RF

- 框以左上角为原点，x 向右、y 向下。x1、y1 包含，x2、y2 不包含。labels 目录按最终选用的图像文件名导出 YOLO 文本，每行依次为 target_id、归一化中心 x 和 y、宽和高。类别顺序见 classes.txt。标签覆盖全部 2,799 对样本。
- 这些框是本次生成的 AI 伪标注。利用上一版 280 张帧号一致的可见参考图的近似中心及估计宽高训练了只定位无人机的轻量模型，按多尺度候选生成初框，对预览进行 AI 目视筛查，用邻帧等信息修订部分误框。机型来自采集记录。整理者已对全部标注逐张目视检查。表中保留生成时的 auto 和 review 初筛标记，便于追溯。尚未使用独立标注量化框的定位精度。confidence 是候选定位得分，非正确概率，单独目视给框时留空。review 涵盖修订框、小目标、截断、模糊、疑似重影等情形。未定位不等于无无人机背景。
- 原始视频和 IQ 压缩包需从 ScienceDB 另行获取。iq_archive 和 iq_member 可定位原始复数 IQ。spectra 下为从相应原始 IQ 重算的 512 × 512 灰度时频图。采样率 100 MS/s，每段 50 ms。采用 1024 点对称 Hamming 窗、无重叠，取 4,882 个完整窗，舍弃末 832 个采样点。线性功率按面积平均后在固定的 −50 到 30 dB 相对范围内转灰度，未做 dBm 标定。横轴向右为时间，纵轴从上到下为高频到低频。参数见 prepare_spectra.py。

## 论文实验注意事项

原图中的日期、云台读数、场景和拍摄顺序可能泄露类别。训练整图时建议在读取阶段屏蔽固定叠字区，仅给模型输入所需像素或信号。不要把样本名、时间或场次字段作为分类特征。可分开报告时间配对与加入同场次补配后的结果，并用相同划分对比 RF、RGB 和融合。利用目标框辅助分类时，请说明测试阶段如何取得目标位置。

本批来自 5 种机型和 8 段录制。相邻视频帧强相关，2,799 对不能等同于独立飞行。优先按 recording 分组，补配图与同源场次放在同一组。C1 和 F1 各只有一段，无法用这批数据实现全部五类的跨场次独立测试。A1、E1、G1 可另做按场次隔离的三类对照。参考框及定位器接触过这批数据，若要评测检测器或端到端性能，需要独立标注的测试集。

## 复现与修订

用 Python 3.10 或更新版本运行脚本。重建数据还需要 NumPy、SciPy、OpenCV、PyYAML、libarchive-c，以及支持 RAR5 的 libarchive 和 bsdtar（Windows 可使用 tar.exe）。抽帧时用 OpenCV 4.13 的 FFmpeg 后端顺序解码。

在独立工作目录中保留本仓库的脚本和 annotations.csv。将官方 V1 数据解压到另一个目录，确认该目录包含 RF_raw、raw_data 和 samples，再把下方路径替换为你的原始数据目录。

```sh
python extract.py --source "/path/to/DroneRFc-MM"
python fallback.py --source "/path/to/DroneRFc-MM"
python restore_supplement.py --source "/path/to/DroneRFc-MM"
python prepare_spectra.py --source "/path/to/DroneRFc-MM"
python export_yolo.py annotations.csv --out labels
python make_viewer.py
```

这组命令复用已发布的标注和补配帧号，重建媒体与 YOLO 标签。不会重新训练定位器或重做逐帧复核。导出标签时指定空目录。用浏览器导出的修订表制作新标签可执行 `python export_yolo.py annotations_reviewed.csv --out labels_reviewed`。

## 引用

请引用 [DroneRFc-MM V1 数据集](https://doi.org/10.57760/sciencedb.j00173.00094) 与 [配套论文](https://doi.org/10.11999/JEIT260889)。完整作者、修改记录和许可见 [DATA_LICENSE.md](DATA_LICENSE.md)。
