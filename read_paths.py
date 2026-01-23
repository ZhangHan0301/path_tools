#!/usr/bin/env python3
import argparse
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class PathData:
    start_paths: list
    paths: list
    path_list: list


_BACKEND_FORCED = False


def set_matplotlib_backend(backend):
    global _BACKEND_FORCED
    if backend:
        import matplotlib

        matplotlib.use(backend)
        _BACKEND_FORCED = True


def ensure_agg_backend_if_needed(show, save_fig):
    if save_fig is not None and not show and not _BACKEND_FORCED:
        import matplotlib

        matplotlib.use("Agg")


def has_display():
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def add_search_radius_marker(ax, center_x, center_y, radius):
    from matplotlib.patches import Circle

    circle = Circle(
        (center_x, center_y),
        radius,
        fill=False,
        edgecolor="#d62728",
        linestyle="--",
        linewidth=1.1,
        alpha=0.8,
    )
    ax.add_patch(circle)


def build_plot_from_args(args, data, show=False, save_fig=None, close_fig=True):
    fig = None
    ax = None

    show_correspondences = args.show_correspondences or args.correspondences_only
    if show_correspondences:
        correspondences_file = args.correspondences_file
        if correspondences_file is None:
            correspondences_file = args.paths_dir / "correspondences.txt"
        if args.correspondences_mode in ("count", "outline") and not correspondences_file.is_file():
            raise SystemExit(
                "correspondences.txt not found at {path}. "
                "Run generate_paths.py --generate-correspondences "
                "or pass --correspondences-file.".format(path=correspondences_file)
            )
        fig, ax = plot_correspondences(
            correspondences_file,
            voxel_size=args.voxel_size,
            search_radius=args.search_radius,
            offset_x=args.offset_x,
            offset_y=args.offset_y,
            voxel_num_x=args.voxel_num_x,
            voxel_num_y=args.voxel_num_y,
            sample_step=args.correspondences_sample_step,
            show_zero=args.correspondences_show_zero,
            mode=args.correspondences_mode,
            save_fig=None,
            title=None,
            ax=None,
            show=False,
            close_fig=False,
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
            close_fig=False,
        )

    if ax is not None and args.mark_search_radius:
        center_x, center_y = args.radius_center
        add_search_radius_marker(ax, center_x, center_y, args.search_radius)

    if ax is not None:
        if show_correspondences and args.correspondences_only:
            if args.correspondences_mode == "grid":
                ax.set_title("Collision Grid (Lines Only)")
            elif args.correspondences_mode == "outline":
                ax.set_title("Collision Grid (Voxel Outlines)")
            else:
                ax.set_title("Correspondences (Path Count Per Voxel)")
        elif show_correspondences:
            if args.correspondences_mode == "grid":
                ax.set_title("Local Planner Paths + Collision Grid")
            elif args.correspondences_mode == "outline":
                ax.set_title("Local Planner Paths + Collision Grid")
            else:
                ax.set_title("Local Planner Paths + Correspondences")
        else:
            ax.set_title("Local Planner Paths")

    if fig is not None:
        if save_fig is not None:
            fig.savefig(save_fig, dpi=200, bbox_inches="tight")
        if show:
            import matplotlib.pyplot as plt

            plt.show()
        if close_fig:
            import matplotlib.pyplot as plt

            plt.close(fig)

    return fig, ax


def show_gui(fig, window_title="Local Planner Viewer"):
    import tkinter as tk
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

    root = tk.Tk()
    root.title(window_title)

    canvas = FigureCanvasTkAgg(fig, master=root)
    canvas.draw()
    canvas.get_tk_widget().pack(fill="both", expand=True)

    toolbar = NavigationToolbar2Tk(canvas, root)
    toolbar.update()

    root.mainloop()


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
    close_fig=True,
):
    if sample_step < 1:
        raise ValueError("sample_step must be >= 1")

    ensure_agg_backend_if_needed(show, save_fig)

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

    if owns_fig and close_fig:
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
            yield voxel_id, x_val, y_val, ind_x, ind_y, scale_y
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
    sample_step=1,
    show_zero=False,
    mode="grid",
    save_fig=None,
    title=None,
    ax=None,
    show=True,
    close_fig=True,
):
    if sample_step < 1:
        raise ValueError("sample_step must be >= 1")

    ensure_agg_backend_if_needed(show, save_fig)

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

    if mode not in ("grid", "count", "outline"):
        raise ValueError("mode must be 'grid', 'count', or 'outline'")

    if mode == "count":
        xs = []
        ys = []
        vals = []
        voxel_num = voxel_num_x * voxel_num_y
        counts = read_correspondences(correspondences_file, voxel_num)

        for voxel_id, x_val, y_val, ind_x, ind_y, _scale_y in iter_voxel_points(
            voxel_size,
            search_radius,
            offset_x,
            offset_y,
            voxel_num_x,
            voxel_num_y,
        ):
            if sample_step > 1 and (ind_x % sample_step != 0 or ind_y % sample_step != 0):
                continue
            count = counts[voxel_id]
            if count == 0 and not show_zero:
                continue
            xs.append(x_val)
            ys.append(y_val)
            vals.append(count)

        scatter = ax.scatter(xs, ys, c=vals, s=8, cmap="viridis", alpha=0.7)
        fig.colorbar(scatter, ax=ax, label="Path count")
    elif mode == "outline":
        from matplotlib.collections import LineCollection

        voxel_num = voxel_num_x * voxel_num_y
        counts = read_correspondences(correspondences_file, voxel_num)

        half_w = voxel_size * 0.5
        line_color = "#666666"
        line_alpha = 0.45
        line_width = 0.6
        segments = []

        for voxel_id, x_val, y_val, ind_x, ind_y, scale_y in iter_voxel_points(
            voxel_size,
            search_radius,
            offset_x,
            offset_y,
            voxel_num_x,
            voxel_num_y,
        ):
            if sample_step > 1 and (ind_x % sample_step != 0 or ind_y % sample_step != 0):
                continue
            count = counts[voxel_id]
            if count == 0 and not show_zero:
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
    else:
        x_indices = range(0, voxel_num_x, sample_step)
        y_indices = range(0, voxel_num_y, sample_step)
        x_vals = []
        scale_vals = []
        for ind_x in x_indices:
            x_val = offset_x - voxel_size * ind_x
            scale_y = x_val / offset_x + search_radius / offset_y * (offset_x - x_val) / offset_x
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

    if save_fig is not None:
        fig.savefig(save_fig, dpi=200, bbox_inches="tight")

    if show:
        plt.show()

    if owns_fig and close_fig:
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
        "--correspondences-sample-step",
        type=int,
        default=3,
        help="Plot every Nth voxel along each axis.",
    )
    parser.add_argument(
        "--correspondences-mode",
        choices=("grid", "count", "outline"),
        default="outline",
        help="Render correspondences as grid lines, per-voxel counts, or voxel outlines.",
    )
    parser.add_argument(
        "--backend",
        help="Matplotlib backend (e.g., TkAgg, Qt5Agg, Agg).",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Open a GUI window with the plot (TkAgg backend).",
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
        "--mark-search-radius",
        action="store_true",
        help="Draw a circle representing search_radius.",
    )
    parser.add_argument(
        "--radius-center",
        type=float,
        nargs=2,
        metavar=("X", "Y"),
        default=(0.0, 0.0),
        help="Center point for the search_radius marker.",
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

    if args.gui and args.backend and args.backend.lower() not in ("tkagg", "tk"):
        raise SystemExit("GUI mode requires TkAgg backend. Use --backend TkAgg.")

    if args.gui and not args.backend:
        set_matplotlib_backend("TkAgg")
    else:
        set_matplotlib_backend(args.backend)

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

    if args.gui:
        if not has_display():
            save_fig = args.save_fig or args.paths_dir / "paths_plot.png"
            print("No display detected; saving figure to {path}".format(path=save_fig))
            build_plot_from_args(args, data, show=False, save_fig=save_fig, close_fig=True)
            return

        fig, _ax = build_plot_from_args(args, data, show=False, save_fig=args.save_fig, close_fig=False)
        if fig is None:
            raise SystemExit("No plot data to display.")
        show_gui(fig)
        return

    show = not args.no_show
    save_fig = args.save_fig
    if show and not has_display():
        if not args.backend:
            set_matplotlib_backend("Agg")
        if save_fig is None:
            save_fig = args.paths_dir / "paths_plot.png"
        print("No display detected; saving figure to {path}".format(path=save_fig))
        show = False

    build_plot_from_args(args, data, show=show, save_fig=save_fig, close_fig=True)


if __name__ == "__main__":
    main()
