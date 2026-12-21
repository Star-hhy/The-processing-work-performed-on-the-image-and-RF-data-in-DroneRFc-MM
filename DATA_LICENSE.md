# 数据许可与引用

原始数据由虞涛菘等发布。本仓库由 Star-hhy 整理，提供 DroneRFc-MM V1 的衍生数据。原始数据、衍生的图像、时频图、坐标标注、配对清单及浏览页内嵌数据采用 [知识共享署名-相同方式共享 4.0 国际许可协议（CC BY-SA 4.0）](https://creativecommons.org/licenses/by-sa/4.0/)。再分发时请保留署名和许可链接，注明修改，并按相同许可共享改编数据。

- **数据集**　虞涛菘等，DroneRFc-MM: 反无人机多模态实测数据集，V1，Science Data Bank，2026。[数据 DOI](https://doi.org/10.57760/sciencedb.j00173.00094) · [ScienceDB 记录](https://www.scidb.cn/detail?dataSetId=0af05173ce5d45528ebd707d67f3d641)
- **论文**　虞涛菘，杨倩倩，胡卓，李明锴，吴嘉俊，苏煜繁，潘俊宇，史治国，陈积明。DroneRFc-MM: 反无人机多模态实测数据集。电子与信息学报，2026，48(11)，4625–4632。[论文 DOI](https://doi.org/10.11999/JEIT260889)

本次处理包括按 IQ 时间戳抽取云台视频全帧、选用同场次补配帧、生成并复核 AI 边界框、从 IQ 计算灰度时频图、编制配对索引及导出 YOLO 标签。本仓库的标注和配对由衍生版本制作，原作者未提供这些逐帧边界框。

本仓库新增的程序代码（Python 脚本与查看器程序部分）按 [MIT 许可](LICENSE) 提供。
