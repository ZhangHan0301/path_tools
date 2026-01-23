#!/usr/bin/env python3
import argparse
import math
import os
from pathlib import Path

try:
    import numpy as np
except ImportError as exc:
    raise SystemExit("numpy is required for generate_paths_no_scaley.py") from exc


def spline_interpolate(x_vals, y_vals, x_query):
    x = np.asarray(x_vals, dtype=float)
    y = np.asarray(y_vals, dtype=float)
    xq = np.asarray(x_query, dtype=float)

    if x.size != y.size:
        raise ValueError("x and y must have the same length")
    if x.size < 2:
        raise ValueError("need at least two points for spline")
    if x.size == 2:
        return np.interp(xq, x, y)

    h = np.diff(x)
    if np.any(h <= 0):
        raise ValueError("x must be strictly increasing")

    n = x.size
    a = np.zeros((n, n), dtype=float)
    b = np.zeros(n, dtype=float)

    # Not-a-knot boundary conditions.
    a[0, 0] = -h[1]
    a[0, 1] = h[0] + h[1]
    a[0, 2] = -h[0]
    b[0] = 0.0

    for i in range(1, n - 1):
        a[i, i - 1] = h[i - 1]
        a[i, i] = 2.0 * (h[i - 1] + h[i])
        a[i, i + 1] = h[i]
        b[i] = 6.0 * ((y[i + 1] - y[i]) / h[i] - (y[i] - y[i - 1]) / h[i - 1])

    a[n - 1, n - 3] = -h[n - 2]
    a[n - 1, n - 2] = h[n - 3] + h[n - 2]
    a[n - 1, n - 1] = -h[n - 3]
    b[n - 1] = 0.0

    m = np.linalg.solve(a, b)

    yq = np.empty_like(xq, dtype=float)
    for idx, x_val in enumerate(xq):
        if x_val <= x[0]:
            i = 0
        elif x_val >= x[-1]:
            i = n - 2
        else:
            i = int(np.searchsorted(x, x_val)) - 1

        hi = x[i + 1] - x[i]
        t = x[i + 1] - x_val
        u = x_val - x[i]

        yq[idx] = (
            m[i] * (t ** 3) / (6.0 * hi)
            + m[i + 1] * (u ** 3) / (6.0 * hi)
            + (y[i] - m[i] * hi * hi / 6.0) * (t / hi)
            + (y[i + 1] - m[i + 1] * hi * hi / 6.0) * (u / hi)
        )

    return yq


def write_ply_header(file_obj, vertex_count, fields):
    file_obj.write("ply\n")
    file_obj.write("format ascii 1.0\n")
    file_obj.write(f"element vertex {vertex_count}\n")
    for field in fields:
        file_obj.write(field + "\n")
    file_obj.write("end_header\n")


def generate_paths():
    dis = 1.0
    angle = 27.0
    delta_angle = angle / 3.0
    scale = 0.65
    step_count = int(round(angle / delta_angle)) * 2 + 1

    path_start_all = []
    path_all = []
    path_list = []

    path_id = 0
    group_id = 0

    start_r = np.arange(0.0, dis + 1e-9, 0.01)

    for i in range(step_count):
        shift1 = -angle + i * delta_angle

        waypts_r = [0.0, dis]
        waypts_shift = [0.0, shift1]
        path_start_shift = spline_interpolate(waypts_r, waypts_shift, start_r)

        path_start_x = start_r * np.cos(np.deg2rad(path_start_shift))
        path_start_y = start_r * np.sin(np.deg2rad(path_start_shift))

        for x_val, y_val in zip(path_start_x, path_start_y):
            path_start_all.append((x_val, y_val, 0.0, group_id))

        for j in range(step_count):
            shift2 = (-angle * scale + shift1) + j * (delta_angle * scale)

            for k in range(step_count):
                shift3 = (-angle * scale * scale + shift2) + k * (delta_angle * scale * scale)

                waypts_r = list(start_r) + [2.0 * dis, 3.0 * dis - 0.001, 3.0 * dis]
                waypts_shift = list(path_start_shift) + [shift2, shift3, shift3]

                path_r = np.arange(0.0, waypts_r[-1] + 1e-9, 0.01)
                path_shift = spline_interpolate(waypts_r, waypts_shift, path_r)

                path_x = path_r * np.cos(np.deg2rad(path_shift))
                path_y = path_r * np.sin(np.deg2rad(path_shift))

                for x_val, y_val in zip(path_x, path_y):
                    path_all.append((x_val, y_val, 0.0, path_id, group_id))

                path_list.append((path_x[-1], path_y[-1], 0.0, path_id, group_id))
                path_id += 1

        group_id += 1

    return path_start_all, path_all, path_list


def write_paths(output_dir, path_start_all, path_all, path_list):
    output_dir.mkdir(parents=True, exist_ok=True)

    start_path_file = output_dir / "startPaths.ply"
    with start_path_file.open("w", encoding="utf-8") as f:
        write_ply_header(
            f,
            len(path_start_all),
            [
                "property float x",
                "property float y",
                "property float z",
                "property int group_id",
            ],
        )
        for row in path_start_all:
            f.write(f"{row[0]} {row[1]} {row[2]} {int(row[3])}\n")

    paths_file = output_dir / "paths.ply"
    with paths_file.open("w", encoding="utf-8") as f:
        write_ply_header(
            f,
            len(path_all),
            [
                "property float x",
                "property float y",
                "property float z",
                "property int path_id",
                "property int group_id",
            ],
        )
        for row in path_all:
            f.write(f"{row[0]} {row[1]} {row[2]} {int(row[3])} {int(row[4])}\n")

    path_list_file = output_dir / "pathList.ply"
    with path_list_file.open("w", encoding="utf-8") as f:
        write_ply_header(
            f,
            len(path_list),
            [
                "property float end_x",
                "property float end_y",
                "property float end_z",
                "property int path_id",
                "property int group_id",
            ],
        )
        for row in path_list:
            f.write(f"{row[0]} {row[1]} {row[2]} {int(row[3])} {int(row[4])}\n")

    return start_path_file, paths_file, path_list_file


def compute_scale_y(x_val, search_radius, offset_x, offset_y, use_scaley):
    if not use_scaley:
        return 1.0
    return x_val / offset_x + search_radius / offset_y * (offset_x - x_val) / offset_x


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
        scale_y = compute_scale_y(x_val, search_radius, offset_x, offset_y, use_scaley)
        for ind_y in range(voxel_num_y):
            y_val = scale_y * (offset_y - voxel_size * ind_y)
            yield voxel_id, x_val, y_val, ind_x, ind_y, scale_y
            voxel_id += 1


def unique_path_ids_from_indices(indices, path_ids):
    if not indices:
        return []
    indices.sort()
    ids = []
    last_id = None
    for idx in indices:
        path_id = int(path_ids[idx])
        if path_id != last_id:
            ids.append(path_id)
            last_id = path_id
    return ids


def generate_correspondences_grid(
    path_all,
    output_file,
    search_radius=0.55,
    voxel_size=0.02,
    offset_x=3.2,
    offset_y=4.5,
    voxel_num_x=161,
    voxel_num_y=451,
    use_scaley=False,
):
    path_points = np.array([(row[0], row[1]) for row in path_all], dtype=float)
    path_ids = np.array([row[3] for row in path_all], dtype=int)
    voxel_total = voxel_num_x * voxel_num_y

    try:
        from scipy.spatial import cKDTree

        tree = cKDTree(path_points)
        use_scipy = True
    except Exception:
        tree = None
        use_scipy = False

    counts = [0] * voxel_total
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with output_file.open("w", encoding="utf-8") as f:
        if use_scipy:
            for voxel_id, x_val, y_val, _ind_x, _ind_y, _scale_y in iter_voxel_points(
                voxel_size,
                search_radius,
                offset_x,
                offset_y,
                voxel_num_x,
                voxel_num_y,
                use_scaley,
            ):
                indices = tree.query_ball_point([x_val, y_val], r=search_radius)
                ids = unique_path_ids_from_indices(indices, path_ids)
                counts[voxel_id] = len(ids)
                parts = [str(voxel_id)] + [str(pid) for pid in ids] + ["-1"]
                f.write(" ".join(parts) + "\n")

                if (voxel_id + 1) % 1000 == 0:
                    print(f"Processed {voxel_id + 1}/{voxel_total} voxels")
        else:
            print("scipy not available; using slower grid search for correspondences.")

            min_x = min(path_points[:, 0].min(), offset_x - voxel_size * (voxel_num_x - 1))
            if use_scaley:
                min_scale_y = compute_scale_y(0.0, search_radius, offset_x, offset_y, True)
                min_y = min(
                    path_points[:, 1].min(),
                    min_scale_y * (offset_y - voxel_size * (voxel_num_y - 1)),
                )
            else:
                min_y = min(path_points[:, 1].min(), offset_y - voxel_size * (voxel_num_y - 1))

            cell_size = search_radius
            inv_cell = 1.0 / cell_size
            buckets = {}
            for idx, (x_val, y_val) in enumerate(path_points):
                ix = int(math.floor((x_val - min_x) * inv_cell))
                iy = int(math.floor((y_val - min_y) * inv_cell))
                buckets.setdefault((ix, iy), []).append(idx)

            neighbor_range = int(math.ceil(search_radius / cell_size))
            radius_sq = search_radius * search_radius
            points_x = path_points[:, 0]
            points_y = path_points[:, 1]

            for voxel_id, x_val, y_val, _ind_x, _ind_y, _scale_y in iter_voxel_points(
                voxel_size,
                search_radius,
                offset_x,
                offset_y,
                voxel_num_x,
                voxel_num_y,
                use_scaley,
            ):
                ix = int(math.floor((x_val - min_x) * inv_cell))
                iy = int(math.floor((y_val - min_y) * inv_cell))

                candidate_indices = []
                for dx in range(-neighbor_range, neighbor_range + 1):
                    for dy in range(-neighbor_range, neighbor_range + 1):
                        bucket = buckets.get((ix + dx, iy + dy))
                        if bucket:
                            candidate_indices.extend(bucket)

                matched = []
                for point_idx in candidate_indices:
                    dx = points_x[point_idx] - x_val
                    dy = points_y[point_idx] - y_val
                    if dx * dx + dy * dy <= radius_sq:
                        matched.append(point_idx)

                ids = unique_path_ids_from_indices(matched, path_ids)
                counts[voxel_id] = len(ids)
                parts = [str(voxel_id)] + [str(pid) for pid in ids] + ["-1"]
                f.write(" ".join(parts) + "\n")

                if (voxel_id + 1) % 1000 == 0:
                    print(f"Processed {voxel_id + 1}/{voxel_total} voxels")

    return counts


def plot_paths(ax, path_all, sample_step=2):
    paths_by_id = {}
    group_by_path = {}
    point_index_by_path = {}

    for x_val, y_val, _z_val, path_id, group_id in path_all:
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


def plot_collision_outlines(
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
):
    from matplotlib.collections import LineCollection

    segments = []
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
        if counts[voxel_id] == 0:
            continue

        half_w = voxel_size * 0.5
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


def has_display():
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def main():
    parser = argparse.ArgumentParser(
        description="Generate paths and collision grid with optional scaleY and visualize."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory for generated files (defaults to paths_no_scaley or paths_scaley).",
    )
    parser.add_argument(
        "--use-scaley",
        action="store_true",
        help="Enable scaleY deformation for the collision grid.",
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
        "--path-sample-step",
        type=int,
        default=2,
        help="Plot every Nth point in each path.",
    )
    parser.add_argument(
        "--grid-sample-step",
        type=int,
        default=3,
        help="Plot every Nth voxel along each axis.",
    )
    parser.add_argument(
        "--search-radius",
        type=float,
        default=0.65,
        help="Search radius for correspondence generation.",
    )
    parser.add_argument(
        "--voxel-size",
        type=float,
        default=0.2,
        help="Voxel size for correspondence generation.",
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

    if args.output_dir is None:
        suffix = "paths_scaley" if args.use_scaley else "paths_no_scaley"
        args.output_dir = Path(__file__).resolve().parent / suffix

    path_start_all, path_all, path_list = generate_paths()
    write_paths(args.output_dir, path_start_all, path_all, path_list)

    correspondences_file = args.output_dir / "correspondences.txt"
    counts = generate_correspondences_grid(
        path_all,
        correspondences_file,
        search_radius=args.search_radius,
        voxel_size=args.voxel_size,
        offset_x=args.offset_x,
        offset_y=args.offset_y,
        voxel_num_x=args.voxel_num_x,
        voxel_num_y=args.voxel_num_y,
        use_scaley=args.use_scaley,
    )

    show = not args.no_show
    save_fig = args.save_fig
    if show and not has_display():
        if save_fig is None:
            suffix = "scaley" if args.use_scaley else "no_scaley"
            save_fig = args.output_dir / f"plot_{suffix}.png"
        print("No display detected; saving figure to {path}".format(path=save_fig))
        show = False

    if not show or save_fig is not None:
        import matplotlib

        matplotlib.use("Agg")

    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 7))
    title = "Paths + Collision Grid (scaleY)" if args.use_scaley else "Paths + Collision Grid (No scaleY)"
    ax.set_title(title)
    ax.set_xlabel("X (m)")
    ax.set_ylabel("Y (m)")
    ax.set_aspect("equal", adjustable="box")
    ax.grid(True, linestyle="--", alpha=0.3)

    plot_collision_outlines(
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
    )
    plot_paths(ax, path_all, sample_step=args.path_sample_step)

    if save_fig is not None:
        fig.savefig(save_fig, dpi=200, bbox_inches="tight")

    if show:
        plt.show()

    plt.close(fig)

    print("Wrote output to {dir}".format(dir=args.output_dir))
    print("Correspondences: {path}".format(path=correspondences_file))


if __name__ == "__main__":
    main()
