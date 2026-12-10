import { formatConfidence, type Detection } from "~/lib/food-categories";

export function AnnotatedFrame({
  image,
  alt,
  detections,
}: {
  image: string;
  alt: string;
  detections: Detection[];
}) {
  return (
    <div>
      <div className="relative">
        <img src={image} alt={alt} className="w-full rounded-box" />
        {detections.map((detection) => (
          <div
            key={`${detection.label}-${detection.x}-${detection.y}-${detection.width}-${detection.height}`}
            className="absolute border-2 border-amber-400 bg-amber-400/15"
            style={{
              left: `${detection.x * 100}%`,
              top: `${detection.y * 100}%`,
              width: `${detection.width * 100}%`,
              height: `${detection.height * 100}%`,
            }}
          >
            <span className="badge badge-sm badge-neutral absolute top-1 left-1 max-w-[calc(100%-0.5rem)] truncate">
              {detection.label} {formatConfidence(detection.confidence)}
            </span>
          </div>
        ))}
      </div>
      {detections.length > 0 ? (
        <ul className="mt-3 flex flex-wrap gap-2">
          {detections.map((detection) => (
            <li
              key={`${detection.label}-${detection.confidence}-${detection.x}-${detection.y}`}
            >
              <span className="badge badge-neutral">
                {detection.label} {formatConfidence(detection.confidence)}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 text-sm text-base-content/70">
          This frame has no detections.
        </p>
      )}
    </div>
  );
}
