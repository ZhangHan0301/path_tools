#!/usr/bin/env python3
import argparse
from dataclasses import dataclass
from pathlib import Path


@dataclass
class PathData:
    start_paths: list
    paths: list
    path_list: list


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
    start_paths_file = paths_dir / "startPaths.ply"
    paths_file = paths_dir / "paths.ply"
    path_list_file = paths_dir / "pathList.ply"

    start_rows = read_ply_vertices(start_paths_file, 4)
    paths_rows = read_ply_vertices(paths_file, 5)
    path_list_rows = read_ply_vertices(path_list_file, 5)

    start_paths = [
        (float(row[0]), float(row[1]), float(row[2]), int(row[3]))
        for row in start_rows
    ]
    paths = [
        (float(row[0]), float(row[1]), float(row[2]), int(row[3]), int(row[4]))
        for row in paths_rows
    ]
    path_list = [
        (float(row[0]), float(row[1]), float(row[2]), int(row[3]), int(row[4]))
        for row in path_list_rows
    ]

    return PathData(start_paths=start_paths, paths=paths, path_list=path_list)


def plot_paths(
    data,
    color_by="group",
    sample_step=1,
    show_start=False,
    show_endpoints=False,
    save_fig=None,
    title=None,
    ax=None,
    show=True,
):
    if sample_step < 1:
        raise ValueError("sample_step must be >= 1")

    if save_fig is not None and not show:
        import matplotlib

        matplotlib.use("Agg")

    import matplotlib.pyplot as plt

    owns_fig = False
    if ax is None:
        fig, ax = plt.subplots(figsize=(9, 7))
        owns_fig = True
        ax.set_xlabel("X (m)")
        ax.set_ylabel("Y (m)")
        ax.set_aspect("equal", adjustable="box")
        ax.grid(True, linestyle="--", alpha=0.3)
    else:
        fig = ax.figure

    if title is not None:
        ax.set_title(title)

    paths_by_id = {}
    group_by_path = {}
    point_index_by_path = {}

    for x_val, y_val, _z_val, path_id, group_id in data.paths:
        point_index = point_index_by_path.get(path_id, 0)
        if point_index % sample_step == 0:
            if path_id not in paths_by_id:
                paths_by_id[path_id] = ([], [])
                group_by_path[path_id] = group_id
            paths_by_id[path_id][0].append(x_val)
            paths_by_id[path_id][1].append(y_val)
        point_index_by_path[path_id] = point_index + 1

    if color_by == "group":
        color_map = plt.get_cmap("tab10")
        for path_id in sorted(paths_by_id.keys()):
            group_id = group_by_path[path_id]
            color = color_map(group_id % 10)
            xs, ys = paths_by_id[path_id]
            ax.plot(xs, ys, linewidth=0.8, alpha=0.7, color=color)
    elif color_by == "path":
        color_map = plt.get_cmap("turbo")
        max_path_id = max(paths_by_id.keys()) if paths_by_id else 1
        for path_id in sorted(paths_by_id.keys()):
            color = color_map(path_id / max_path_id if max_path_id else 0.0)
            xs, ys = paths_by_id[path_id]
            ax.plot(xs, ys, linewidth=0.7, alpha=0.6, color=color)
    else:
        for path_id in sorted(paths_by_id.keys()):
            xs, ys = paths_by_id[path_id]
            ax.plot(xs, ys, linewidth=0.7, alpha=0.6, color="black")

    if show_start:
        start_x = [row[0] for row in data.start_paths]
        start_y = [row[1] for row in data.start_paths]
        ax.scatter(start_x, start_y, s=6, c="black", alpha=0.6, label="start")

    if show_endpoints:
        end_x = [row[0] for row in data.path_list]
        end_y = [row[1] for row in data.path_list]
        ax.scatter(end_x, end_y, s=12, c="red", alpha=0.8, marker="x", label="end")

    if show_start or show_endpoints:
        ax.legend(loc="upper right")

    if save_fig is not None:
        fig.savefig(save_fig, dpi=200, bbox_inches="tight")

    if show:
        plt.show()

    if owns_fig:
        plt.close(fig)

    return fig, ax


def iter_voxel_points(
    voxel_size,
    search_radius,
    offset_x,
    offset_y,
    voxel_num_x,
    voxel_num_y,
):
    voxel_id = 0
    for ind_x in range(voxel_num_x):
        x_val = offset_x - voxel_size * ind_x
        scale_y = x_val / offset_x + search_radius / offset_y * (offset_x - x_val) / offset_x
        for ind_y in range(voxel_num_y):
            y_val = scale_y * (offset_y - voxel_size * ind_y)
            yield voxel_id, x_val, y_val
            voxel_id += 1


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


def plot_correspondences(
    correspondences_file,
    voxel_size,
    search_radius,
    offset_x,
    offset_y,
    voxel_num_x,
    voxel_num_y,
    show_zero=False,
    save_fig=None,
    title=None,
    ax=None,
    show=True,
):
    if save_fig is not None and not show:
        import matplotlib

        matplotlib.use("Agg")

    import matplotlib.pyplot as plt

    owns_fig = False
    if ax is None:
        fig, ax = plt.subplots(figsize=(9, 7))
        owns_fig = True
        ax.set_xlabel("X (m)")
        ax.set_ylabel("Y (m)")
        ax.set_aspect("equal", adjustable="box")
        ax.grid(True, linestyle="--", alpha=0.3)
    else:
        fig = ax.figure

    if title is not None:
        ax.set_title(title)

    voxel_num = voxel_num_x * voxel_num_y
    counts = read_correspondences(correspondences_file, voxel_num)

    xs = []
    ys = []
    vals = []
    for voxel_id, x_val, y_val in iter_voxel_points(
        voxel_size,
        search_radius,
        offset_x,
        offset_y,
        voxel_num_x,
        voxel_num_y,
    ):
        count = counts[voxel_id]
        if count == 0 and not show_zero:
            continue
        xs.append(x_val)
        ys.append(y_val)
        vals.append(count)

    scatter = ax.scatter(xs, ys, c=vals, s=8, cmap="viridis", alpha=0.7)
    fig.colorbar(scatter, ax=ax, label="Path count")

    if save_fig is not None:
        fig.savefig(save_fig, dpi=200, bbox_inches="tight")

    if show:
        plt.show()

    if owns_fig:
        plt.close(fig)

    return fig, ax


def main():
    default_dir = Path(__file__).resolve().parents[1] / "paths"
    parser = argparse.ArgumentParser(description="Read generated local planner paths.")
    parser.add_argument(
        "--paths-dir",
        type=Path,
        default=default_dir,
        help="Directory containing generated path files.",
    )
    parser.add_argument(
        "--show-correspondences",
        action="store_true",
        help="Visualize correspondences.txt on the voxel grid.",
    )
    parser.add_argument(
        "--correspondences-only",
        action="store_true",
        help="Only plot correspondences (skip paths).",
    )
    parser.add_argument(
        "--correspondences-file",
        type=Path,
        help="Path to correspondences.txt (defaults to paths-dir).",
    )
    parser.add_argument(
        "--correspondences-show-zero",
        action="store_true",
        help="Show voxels with zero path count.",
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
        "--sample-step",
        type=int,
        default=1,
        help="Plot every Nth point in each path.",
    )
    parser.add_argument(
        "--color-by",
        choices=("group", "path", "none"),
        default="group",
        help="Color paths by group id, path id, or use a single color.",
    )
    parser.add_argument(
        "--show-start",
        action="store_true",
        help="Plot start path points.",
    )
    parser.add_argument(
        "--show-endpoints",
        action="store_true",
        help="Plot end points for each path.",
    )
    parser.add_argument(
        "--search-radius",
        type=float,
        default=0.55,
        help="Search radius used by correspondence generation.",
    )
    parser.add_argument(
        "--voxel-size",
        type=float,
        default=0.02,
        help="Voxel size used by correspondence generation.",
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
    args = parser.parse_args()

    data = load_paths(args.paths_dir)
    print(
        "Loaded start paths: {start_count}, path points: {path_points}, path list: {path_list}".format(
            start_count=len(data.start_paths),
            path_points=len(data.paths),
            path_list=len(data.path_list),
        )
    )
    if data.path_list:
        print("First path endpoint:", data.path_list[0])

    show = not args.no_show
    save_fig = args.save_fig
    fig = None
    ax = None

    show_correspondences = args.show_correspondences or args.correspondences_only
    if show_correspondences:
        correspondences_file = args.correspondences_file
        if correspondences_file is None:
            correspondences_file = args.paths_dir / "correspondences.txt"
        fig, ax = plot_correspondences(
            correspondences_file,
            voxel_size=args.voxel_size,
            search_radius=args.search_radius,
            offset_x=args.offset_x,
            offset_y=args.offset_y,
            voxel_num_x=args.voxel_num_x,
            voxel_num_y=args.voxel_num_y,
            show_zero=args.correspondences_show_zero,
            save_fig=None,
            title=None,
            ax=None,
            show=False,
        )

    if not args.correspondences_only:
        fig, ax = plot_paths(
            data,
            color_by=args.color_by,
            sample_step=args.sample_step,
            show_start=args.show_start,
            show_endpoints=args.show_endpoints,
            save_fig=None,
            title=None,
            ax=ax,
            show=False,
        )

    if ax is not None:
        if show_correspondences and args.correspondences_only:
            ax.set_title("Correspondences (Path Count Per Voxel)")
        elif show_correspondences:
            ax.set_title("Local Planner Paths + Correspondences")
        else:
            ax.set_title("Local Planner Paths")

    if fig is not None:
        if save_fig is not None:
            fig.savefig(save_fig, dpi=200, bbox_inches="tight")
        if show:
            import matplotlib.pyplot as plt

            plt.show()
        import matplotlib.pyplot as plt

        plt.close(fig)


if __name__ == "__main__":
    main()
