import os
import argparse
from PIL import Image

def valid_size(value):
    iv = int(value)
    if iv < 16 or iv > 544:
        raise argparse.ArgumentTypeError("size must be between 16 and 544")
    return iv

def process_file(src_path, dst_path, width, height, force):
    try:
        with Image.open(src_path) as im:
            im = im.convert("RGBA")
            # Use nearest neighbor to avoid blurring
            resample = Image.NEAREST
            if force:
                # Force exact resize (may change aspect ratio)
                out = im.resize((width, height), resample=resample)
            else:
                # Preserve aspect ratio but scale the image to fit the target box.
                # Allow upscaling as well as downscaling and use nearest-neighbor
                # so textures remain sharp (no blur).
                src_w, src_h = im.width, im.height
                # compute scale to fit within target while preserving aspect ratio
                scale = min(width / src_w, height / src_h)
                new_w = max(1, int(round(src_w * scale)))
                new_h = max(1, int(round(src_h * scale)))
                # guard against rounding overshoot
                new_w = min(new_w, width)
                new_h = min(new_h, height)
                resized = im.resize((new_w, new_h), resample=resample)
                out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
                x = (width - new_w) // 2
                y = (height - new_h) // 2
                out.paste(resized, (x, y), resized)
            out.save(dst_path, format="PNG")
            return True, None
    except Exception as e:
        return False, str(e)

def main():
    p = argparse.ArgumentParser(description="Resize all PNG images from input folder to output folder.")
    p.add_argument("input_dir", help="Source folder containing PNG files")
    p.add_argument("output_dir", help="Destination folder for resized PNGs (created if missing)")
    p.add_argument("--width", "-W", type=valid_size, required=True, help="Target width (16-544)")
    p.add_argument("--height", "-H", type=valid_size, required=True, help="Target height (16-544)")
    p.add_argument("--force", "-f", action="store_true", help="Force exact resize (may change aspect ratio). Default: preserve aspect ratio and pad with transparency.")
    p.add_argument("--recursive", "-r", action="store_true", help="Process PNGs recursively in subfolders")
    args = p.parse_args()

    src = os.path.abspath(args.input_dir)
    dst = os.path.abspath(args.output_dir)
    os.makedirs(dst, exist_ok=True)

    files = []
    if args.recursive:
        for root, _, filenames in os.walk(src):
            for fn in filenames:
                if fn.lower().endswith(".png"):
                    rel = os.path.relpath(root, src)
                    outdir = os.path.join(dst, rel)
                    os.makedirs(outdir, exist_ok=True)
                    files.append((os.path.join(root, fn), os.path.join(outdir, fn)))
    else:
        for fn in os.listdir(src):
            if fn.lower().endswith(".png"):
                files.append((os.path.join(src, fn), os.path.join(dst, fn)))

    if not files:
        print("No PNG files found.")
        return

    ok = 0
    fail = 0
    for s, d in files:
        success, err = process_file(s, d, args.width, args.height, args.force)
        if success:
            ok += 1
        else:
            fail += 1
            print(f"Failed: {s} -> {d}: {err}")

    print(f"Done. {ok} succeeded, {fail} failed. Output dir: {dst}")

if __name__ == "__main__":
    main()