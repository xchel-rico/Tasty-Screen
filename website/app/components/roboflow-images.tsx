import type { RoboflowImage } from "~/lib/food-categories";

export function RoboflowImages({
  images,
  className,
}: {
  images: RoboflowImage[];
  className: string;
}) {
  if (images.length === 0) {
    return (
      <div role="status" className="alert mt-6">
        <span>No Roboflow images are available for {className} yet.</span>
      </div>
    );
  }

  return (
    <ul className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-2">
      {images.map((image) => {
        const title = image.name ?? image.id;
        return (
          <li key={image.id} className="card bg-base-200">
            <figure className="relative aspect-[4/3] overflow-hidden">
              <img
                src={image.imageUrl}
                alt={`${className} image ${title}`}
                className="h-full w-full object-cover"
                loading="lazy"
              />
              {image.boxes.map((box, index) => {
                if (!image.width || !image.height || image.width <= 0 || image.height <= 0) {
                  return null;
                }

                const left = (box.x - box.width / 2) / image.width;
                const top = (box.y - box.height / 2) / image.height;
                const width = box.width / image.width;
                const height = box.height / image.height;

                return (
                  <div
                    key={`${image.id}-${index}`}
                    className="absolute border-2 border-amber-400 bg-amber-400/15"
                    style={{
                      left: `${left * 100}%`,
                      top: `${top * 100}%`,
                      width: `${width * 100}%`,
                      height: `${height * 100}%`,
                    }}
                  >
                    <span className="badge badge-sm badge-neutral absolute top-1 left-1 max-w-[calc(100%-0.5rem)] truncate">
                      {box.label}
                    </span>
                  </div>
                );
              })}
            </figure>
            <div className="card-body">
              <h2 className="card-title">{title}</h2>
              <p className="text-sm text-base-content/70">
                {[image.split, image.width && image.height ? `${image.width} × ${image.height}` : null]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
