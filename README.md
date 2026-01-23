路径工具
========

该目录包含用于生成和查看本地规划器路径文件的 Python 工具。

目录结构
--------
- images/：示例与保存的图片（PNG）。
- paths/：默认路径与对应关系输出目录（generate_paths.py 默认）。
- paths_no_scaley/：未启用 scaleY 时的输出目录（generate_paths_no_scaley.py 默认）。
- paths_scaley/：启用 scaleY 时的输出目录（generate_paths_no_scaley.py 默认）。
- scripts：generate_paths.py、generate_paths_no_scaley.py、read_paths.py、visualize_grid_paths.py。

依赖
----
- Python 3
- numpy（必需）
- matplotlib（可视化需要）
- scipy（可选，用于加速对应关系生成）

生成路径（generate_paths.py）
------------------------------
生成路径与对应关系：

```bash
python3 generate_paths.py --output-dir ../paths --generate-correspondences
```

参数说明：

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| --output-dir | ../paths | 输出目录（相对 path_tools）。 |
| --generate-correspondences | false | 生成 correspondences.txt。 |
| --search-radius | 0.55 | 对应关系搜索半径。 |
| --voxel-size | 0.02 | 栅格分辨率。 |
| --offset-x | 3.2 | 栅格 X 起点。 |
| --offset-y | 4.5 | 栅格 Y 起点。 |
| --voxel-num-x | 161 | 栅格 X 个数。 |
| --voxel-num-y | 451 | 栅格 Y 个数。 |

生成路径 + 栅格（generate_paths_no_scaley.py）
-----------------------------------------------
不使用 scaleY（默认输出到 paths_no_scaley）：

```bash
python3 generate_paths_no_scaley.py
```

使用 scaleY（默认输出到 paths_scaley）：

```bash
python3 generate_paths_no_scaley.py --use-scaley
```

参数说明：

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| --output-dir | paths_no_scaley 或 paths_scaley | 输出目录（随 --use-scaley 自动切换）。 |
| --use-scaley | false | 启用 scaleY 变形网格。 |
| --search-radius | 0.55 | 对应关系搜索半径。 |
| --voxel-size | 0.02 | 栅格分辨率。 |
| --offset-x | 3.2 | 栅格 X 起点。 |
| --offset-y | 4.5 | 栅格 Y 起点。 |
| --voxel-num-x | 161 | 栅格 X 个数。 |
| --voxel-num-y | 451 | 栅格 Y 个数。 |
| --path-sample-step | 2 | 路径绘制采样步长。 |
| --grid-sample-step | 3 | 栅格绘制采样步长。 |
| --save-fig | (空) | 保存图片路径。 |
| --no-show | false | 不弹窗显示。 |

读取与可视化（read_paths.py）
-----------------------------
叠加路径与碰撞栅格（示例图片保存到 images/）：

```bash
python3 read_paths.py --paths-dir ../paths --show-correspondences --show-start --save-fig images/paths.png
```

参数说明：

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| --paths-dir | ../paths | 输入路径目录。 |
| --show-correspondences | false | 显示碰撞栅格。 |
| --correspondences-only | false | 只画栅格不画路径。 |
| --correspondences-file | (空) | 指定 correspondences.txt。 |
| --correspondences-mode | outline | outline/grid/count 三种模式。 |
| --correspondences-show-zero | false | 显示无碰撞的格子。 |
| --correspondences-sample-step | 3 | 栅格采样步长。 |
| --sample-step | 1 | 路径采样步长。 |
| --color-by | group | group/path/none 配色。 |
| --show-start | false | 显示起始路径点。 |
| --show-endpoints | false | 显示路径终点。 |
| --search-radius | 0.55 | 仅用于 scaleY/标记圆的显示参数。 |
| --mark-search-radius | false | 绘制 search_radius 圆圈。 |
| --radius-center | 0 0 | 圆圈中心坐标。 |
| --voxel-size | 0.02 | 栅格分辨率。 |
| --offset-x | 3.2 | 栅格 X 起点。 |
| --offset-y | 4.5 | 栅格 Y 起点。 |
| --voxel-num-x | 161 | 栅格 X 个数。 |
| --voxel-num-y | 451 | 栅格 Y 个数。 |
| --save-fig | (空) | 保存图片路径。 |
| --no-show | false | 不弹窗显示。 |
| --backend | (空) | 指定 matplotlib 后端。 |
| --gui | false | 强制使用 Tk GUI 窗口。 |

独立可视化（visualize_grid_paths.py）
------------------------------------
默认使用无 scaleY 网格：

```bash
python3 visualize_grid_paths.py --paths-dir ../path_tools/paths_no_scaley
```

使用 scaleY 网格：

```bash
python3 visualize_grid_paths.py --paths-dir ../paths --use-scaley
```

参数说明：

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| --paths-dir | ../paths | 输入路径目录。 |
| --correspondences-file | (空) | 指定 correspondences.txt。 |
| --grid-mode | outline | outline/grid 两种模式。 |
| --use-scaley | false | 使用 scaleY 变形网格。 |
| --show-zero | false | 显示无碰撞格子。 |
| --path-sample-step | 2 | 路径采样步长。 |
| --grid-sample-step | 3 | 栅格采样步长。 |
| --search-radius | 0.55 | scaleY 变形参数。 |
| --voxel-size | 0.02 | 栅格分辨率。 |
| --offset-x | 3.2 | 栅格 X 起点。 |
| --offset-y | 4.5 | 栅格 Y 起点。 |
| --voxel-num-x | 161 | 栅格 X 个数。 |
| --voxel-num-y | 451 | 栅格 Y 个数。 |
| --save-fig | (空) | 保存图片路径。 |
| --no-show | false | 不弹窗显示。 |
| --backend | (空) | 指定 matplotlib 后端。 |

说明
----
- 输出文件：startPaths.ply、paths.ply、pathList.ply、correspondences.txt
- 文件格式与 localPlanner.cpp 的读取逻辑一致。
