#!/usr/bin/env python3
import argparse
import math
from pathlib import Path

try:
    import numpy as np
except ImportError as exc:
    raise SystemExit("numpy is required for generate_paths.py") from exc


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


def generate_paths(output_dir):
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

    return {
        "start_paths": start_path_file,
        "paths": paths_file,
        "path_list": path_list_file,
        "path_count": path_id,
        "group_count": group_id,
        "path_all": path_all,
    }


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
        x = offset_x - voxel_size * ind_x
        scale_y = x / offset_x + search_radius / offset_y * (offset_x - x) / offset_x
        for ind_y in range(voxel_num_y):
            y = scale_y * (offset_y - voxel_size * ind_y)
            yield voxel_id, x, y
            voxel_id += 1


def generate_correspondences(
    path_all,
    output_file,
    search_radius=0.55,
    voxel_size=0.02,
    offset_x=3.2,
    offset_y=4.5,
    voxel_num_x=161,
    voxel_num_y=451,
):
    path_points = np.array([(row[0], row[1]) for row in path_all], dtype=float)
    path_ids = np.array([row[3] for row in path_all], dtype=int)
    voxel_total = voxel_num_x * voxel_num_y

    use_scipy = True
    try:
        from scipy.spatial import cKDTree
    except ImportError:
        use_scipy = False

    if use_scipy:
        tree = cKDTree(path_points)
        with output_file.open("w", encoding="utf-8") as f:
            for voxel_id, x_val, y_val in iter_voxel_points(
                voxel_size,
                search_radius,
                offset_x,
                offset_y,
                voxel_num_x,
                voxel_num_y,
            ):
                indices = tree.query_ball_point([x_val, y_val], r=search_radius)
                indices.sort()

                parts = [str(voxel_id)]
                last_path_id = None
                for point_idx in indices:
                    path_id = int(path_ids[point_idx])
                    if path_id != last_path_id:
                        parts.append(str(path_id))
                        last_path_id = path_id
                parts.append("-1")
                f.write(" ".join(parts) + "\n")

                if (voxel_id + 1) % 1000 == 0:
                    print(f"Processed {voxel_id + 1}/{voxel_total} voxels")
    else:
        print("scipy not available; using slower grid search for correspondences.")

        min_x = min(path_points[:, 0].min(), offset_x - voxel_size * (voxel_num_x - 1))
        min_y = min(path_points[:, 1].min(), 0.0)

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

        with output_file.open("w", encoding="utf-8") as f:
            for voxel_id, x_val, y_val in iter_voxel_points(
                voxel_size,
                search_radius,
                offset_x,
                offset_y,
                voxel_num_x,
                voxel_num_y,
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

                matched.sort()
                parts = [str(voxel_id)]
                last_path_id = None
                for point_idx in matched:
                    path_id = int(path_ids[point_idx])
                    if path_id != last_path_id:
                        parts.append(str(path_id))
                        last_path_id = path_id
                parts.append("-1")
                f.write(" ".join(parts) + "\n")

                if (voxel_id + 1) % 1000 == 0:
                    print(f"Processed {voxel_id + 1}/{voxel_total} voxels")

    return output_file


def main():
    default_output = Path(__file__).resolve().parents[1] / "path_tools/paths"
    parser = argparse.ArgumentParser(description="Generate local planner paths.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_output,
        help="Output directory for generated files.",
    )
    parser.add_argument(
        "--generate-correspondences",
        action="store_true",
        help="Generate correspondences.txt using the MATLAB parameters.",
    )
    parser.add_argument(
        "--search-radius",
        type=float,
        default=0.55,
        help="Search radius for correspondence generation.",
    )
    parser.add_argument(
        "--voxel-size",
        type=float,
        default=0.02,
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

    result = generate_paths(args.output_dir)
    print(
        "Generated {path_count} paths across {group_count} groups in {output_dir}".format(
            path_count=result["path_count"],
            group_count=result["group_count"],
            output_dir=args.output_dir,
        )
    )

    if args.generate_correspondences:
        output_file = args.output_dir / "correspondences.txt"
        generate_correspondences(
            result["path_all"],
            output_file,
            search_radius=args.search_radius,
            voxel_size=args.voxel_size,
            offset_x=args.offset_x,
            offset_y=args.offset_y,
            voxel_num_x=args.voxel_num_x,
            voxel_num_y=args.voxel_num_y,
        )
        print(f"Generated correspondences: {output_file}")


if __name__ == "__main__":
    main()
