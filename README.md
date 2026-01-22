Path Tools
==========

This folder contains Python helpers for generating and inspecting the local
planner path files.

Requirements
------------
- Python 3
- numpy (required)
- matplotlib (only needed for plotting in read_paths.py)
- scipy (optional, speeds up correspondence generation)

Generate paths
--------------
Generate start paths, paths, and path list files:

```bash
python3 generate_paths.py --output-dir ../paths
```

Generate paths and correspondences.txt in the same output directory:

```bash
python3 generate_paths.py --output-dir ../paths --generate-correspondences
```

Override correspondence parameters (match MATLAB defaults if omitted):

```bash
python3 generate_paths.py \
  --output-dir ../paths \
  --generate-correspondences \
  --search-radius 0.55 \
  --voxel-size 0.02 \
  --offset-x 3.2 \
  --offset-y 4.5 \
  --voxel-num-x 161 \
  --voxel-num-y 451
```

Read and visualize paths
------------------------
Load the generated files and show a plot:

```bash
python3 read_paths.py --paths-dir ../paths --show-start --show-endpoints
```

Visualize correspondences.txt on the voxel grid (defaults to non-zero cells):

```bash
python3 read_paths.py --paths-dir ../paths --show-correspondences
```

Overlay correspondences with the paths:

```bash
python3 read_paths.py --paths-dir ../paths --show-correspondences --show-start
```

Save a figure without opening a window:

```bash
python3 read_paths.py --paths-dir ../paths --no-show --save-fig /tmp/paths.png
```

Color modes and sampling:

```bash
python3 read_paths.py --paths-dir ../paths --color-by group --sample-step 3
```

Notes
-----
- Output files: startPaths.ply, paths.ply, pathList.ply, correspondences.txt
- The file formats match what localPlanner.cpp expects.
