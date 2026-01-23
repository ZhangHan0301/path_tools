#!/usr/bin/env python3
import argparse
import math
import os
from pathlib import Path


def has_display():
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def set_backend(backend):
    if backend:
        import matplotlib

        matplotlib.use(backend)


def read_ply_vertices(path, field_count):
    with path.open("r", encoding="utf-8") as f:
        line = f.readline()
        if not line:
            raise ValueError(f"Empty file: {path}")

        vertex_count = None
        while line:
            if line.startswith("element vertex"):
                parts = line.strip().split()
                if len(parts) == 3:
                    vertex_count = int(parts[2])
            if line.strip() == "end_header":
                break
            line = f.readline()

        if vertex_count is None:
            raise ValueError(f"Missing vertex count in {path}")

        rows = []
        for _ in range(vertex_count):
            line = f.readline()
            if not line:
                break
            parts = line.strip().split()
            if len(parts) != field_count:
                raise ValueError(f"Unexpected field count in {path}: {parts}")
            rows.append(parts)

    if len(rows) != vertex_count:
        raise ValueError(f"Expected {vertex_count} rows, got {len(rows)} in {path}")

    return rows


def load_paths(paths_dir):
    paths_file = paths_dir / "paths.ply"
    rows = read_ply_vertices(paths_file, 5)
    paths = [
        (float(row[0]), float(row[1]), int(row[3]), int(row[4]))
        for row in rows
    ]
    return paths


def read_correspondences(correspondences_file, voxel_num):
    counts = [0] * voxel_num
    with correspondences_file.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            voxel_id = int(parts[0])
            count = 0
            for entry in parts[1:]:
                val = int(entry)
                if val == -1:
                    break
                count += 1
            if 0 <= voxel_id < voxel_num:
                counts[voxel_id] = count
    return counts


def iter_voxel_points(
    voxel_size,
    search_radius,
    offset_x,
    offset_y,
    voxel_num_x,
    voxel_num_y,
    use_scaley,
):
    voxel_id = 0
    for ind_x in range(voxel_num_x):
        x_val = offset_x - voxel_size * ind_x
        if use_scaley:
            scale_y = x_val / offset_x + search_radius / offset_y * (offset_x - x_val) / offset_x
        else:
            scale_y = 1.0
        for ind_y in range(voxel_num_y):
            y_val = scale_y * (offset_y - voxel_size * ind_y)
            yield voxel_id, x_val, y_val, ind_x, ind_y, scale_y
            voxel_id += 1


def plot_paths(ax, paths, sample_step=2):
    paths_by_id = {}
    group_by_path = {}
    point_index_by_path = {}

    for x_val, y_val, path_id, group_id in paths:
        point_index = point_index_by_path.get(path_id, 0)
        if point_index % sample_step == 0:
            if path_id not in paths_by_id:
                paths_by_id[path_id] = ([], [])
                group_by_path[path_id] = group_id
            paths_by_id[path_id][0].append(x_val)
            paths_by_id[path_id][1].append(y_val)
        point_index_by_path[path_id] = point_index + 1

    import matplotlib.pyplot as plt

    color_map = plt.get_cmap("tab10")
    for path_id in sorted(paths_by_id.keys()):
        group_id = group_by_path[path_id]
        xs, ys = paths_by_id[path_id]
        ax.plot(xs, ys, linewidth=0.8, alpha=0.7, color=color_map(group_id % 10))


def plot_grid_outlines(
    ax,
    counts,
    voxel_size,
    search_radius,
    offset_x,
    offset_y,
    voxel_num_x,
    voxel_num_y,
    sample_step=3,
    use_scaley=False,
    show_zero=False,
):
    from matplotlib.collections import LineCollection

    segments = []
    half_w = voxel_size * 0.5
    line_color = "#666666"
    line_alpha = 0.45
    line_width = 0.6

    for voxel_id, x_val, y_val, ind_x, ind_y, scale_y in iter_voxel_points(
        voxel_size,
        search_radius,
        offset_x,
        offset_y,
        voxel_num_x,
        voxel_num_y,
        use_scaley,
    ):
        if sample_step > 1 and (ind_x % sample_step != 0 or ind_y % sample_step != 0):
            continue
        if counts[voxel_id] == 0 and not show_zero:
            continue

        half_h = scale_y * voxel_size * 0.5
        x0 = x_val - half_w
        x1 = x_val + half_w
        y0 = y_val - half_h
        y1 = y_val + half_h
        segments.append([(x0, y0), (x1, y0)])
        segments.append([(x1, y0), (x1, y1)])
        segments.append([(x1, y1), (x0, y1)])
        segments.append([(x0, y1), (x0, y0)])

    if segments:
        collection = LineCollection(
            segments,
            colors=line_color,
            linewidths=line_width,
            alpha=line_alpha,
        )
        ax.add_collection(collection)
        ax.autoscale()


def plot_grid_lines(
    ax,
    voxel_size,
    search_radius,
    offset_x,
    offset_y,
    voxel_num_x,
    voxel_num_y,
    sample_step=3,
    use_scaley=False,
):
    x_indices = range(0, voxel_num_x, sample_step)
    y_indices = range(0, voxel_num_y, sample_step)
    x_vals = []
    scale_vals = []
    for ind_x in x_indices:
        x_val = offset_x - voxel_size * ind_x
        if use_scaley:
            scale_y = x_val / offset_x + search_radius / offset_y * (offset_x - x_val) / offset_x
        else:
            scale_y = 1.0
        x_vals.append(x_val)
        scale_vals.append(scale_y)

    line_color = "#666666"
    line_alpha = 0.35
    line_width = 0.6

    for x_val, scale_y in zip(x_vals, scale_vals):
        y_top = scale_y * offset_y
        y_bottom = scale_y * (offset_y - voxel_size * (voxel_num_y - 1))
        ax.plot([x_val, x_val], [y_top, y_bottom], color=line_color, alpha=line_alpha, linewidth=line_width)

    for ind_y in y_indices:
        y_vals = [scale_y * (offset_y - voxel_size * ind_y) for scale_y in scale_vals]
        ax.plot(x_vals, y_vals, color=line_color, alpha=line_alpha, linewidth=line_width)


def main():
    default_paths = Path(__file__).resolve().parents[1] / "paths"
    parser = argparse.ArgumentParser(description="Visualize grid and paths.")
    parser.add_argument(
        "--paths-dir",
        type=Path,
        default=default_paths,
        help="Directory containing generated path files.",
    )
    parser.add_argument(
        "--correspondences-file",
        type=Path,
        help="Path to correspondences.txt (defaults to paths-dir).",
    )
    parser.add_argument(
        "--grid-mode",
        choices=("outline", "grid"),
        default="outline",
        help="Draw voxel outlines from correspondences or full grid lines.",
    )
    parser.add_argument(
        "--use-scaley",
        action="store_true",
        help="Use scaleY deformation for the grid (matches the original MATLAB grid).",
    )
    parser.add_argument(
        "--show-zero",
        action="store_true",
        help="Draw voxel outlines even when no paths are inside.",
    )
    parser.add_argument(
        "--path-sample-step",
        type=int,
        default=2,
        help="Plot every Nth point in each path.",
    )
    parser.add_argument(
        "--grid-sample-step",
        type=int,
        default=3,
        help="Plot every Nth grid cell or line.",
    )
    parser.add_argument(
        "--search-radius",
        type=float,
        default=0.55,
        help="Search radius for grid deformation when scaleY is enabled.",
    )
    parser.add_argument(
        "--voxel-size",
        type=float,
        default=0.02,
        help="Voxel size for the grid.",
    )
    parser.add_argument(
        "--offset-x",
        type=float,
        default=3.2,
        help="Voxel grid offset in X.",
    )
    parser.add_argument(
        "--offset-y",
        type=float,
        default=4.5,
        help="Voxel grid offset in Y.",
    )
    parser.add_argument(
        "--voxel-num-x",
        type=int,
        default=161,
        help="Voxel grid size in X.",
    )
    parser.add_argument(
        "--voxel-num-y",
        type=int,
        default=451,
        help="Voxel grid size in Y.",
    )
    parser.add_argument(
        "--no-show",
        action="store_true",
        help="Do not display the plot window.",
    )
    parser.add_argument(
        "--save-fig",
        type=Path,
        help="Save the plot to an image file.",
    )
    parser.add_argument(
        "--backend",
        help="Matplotlib backend (e.g., TkAgg, Qt5Agg, Agg).",
    )
    args = parser.parse_args()

    set_backend(args.backend)

    show = not args.no_show
    save_fig = args.save_fig
    if show and not has_display():
        if not args.backend:
            set_backend("Agg")
        if save_fig is None:
            save_fig = args.paths_dir / "grid_paths.png"
        print("No display detected; saving figure to {path}".format(path=save_fig))
        show = False

    paths = load_paths(args.paths_dir)

    if args.grid_mode == "outline":
        correspondences_file = args.correspondences_file
        if correspondences_file is None:
            correspondences_file = args.paths_dir / "correspondences.txt"
        if not correspondences_file.is_file():
            raise SystemExit(
                "correspondences.txt not found at {path}. "
                "Generate correspondences first or pass --correspondences-file.".format(
                    path=correspondences_file
                )
            )
        voxel_num = args.voxel_num_x * args.voxel_num_y
        counts = read_correspondences(correspondences_file, voxel_num)
    else:
        counts = None

    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 7))
    ax.set_title("Grid + Paths")
    ax.set_xlabel("X (m)")
    ax.set_ylabel("Y (m)")
    ax.set_aspect("equal", adjustable="box")
    ax.grid(True, linestyle="--", alpha=0.3)

    if args.grid_mode == "outline":
        plot_grid_outlines(
            ax,
            counts,
            voxel_size=args.voxel_size,
            search_radius=args.search_radius,
            offset_x=args.offset_x,
            offset_y=args.offset_y,
            voxel_num_x=args.voxel_num_x,
            voxel_num_y=args.voxel_num_y,
            sample_step=args.grid_sample_step,
            use_scaley=args.use_scaley,
            show_zero=args.show_zero,
        )
    else:
        plot_grid_lines(
            ax,
            voxel_size=args.voxel_size,
            search_radius=args.search_radius,
            offset_x=args.offset_x,
            offset_y=args.offset_y,
            voxel_num_x=args.voxel_num_x,
            voxel_num_y=args.voxel_num_y,
            sample_step=args.grid_sample_step,
            use_scaley=args.use_scaley,
        )

    plot_paths(ax, paths, sample_step=args.path_sample_step)

    if save_fig is not None:
        fig.savefig(save_fig, dpi=200, bbox_inches="tight")

    if show:
        plt.show()

    plt.close(fig)


if __name__ == "__main__":
    main()
