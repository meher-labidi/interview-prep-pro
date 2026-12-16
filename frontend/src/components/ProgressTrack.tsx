import type { TrackItem } from "../api/types";
import { scoreLevel } from "./ScoreBadge";

/** One numbered tile per question, coloured by the score of the answer. */
export function ProgressTrack({ track, currentPosition }: { track: TrackItem[]; currentPosition?: number }) {
  const answered = track.filter((item) => item.answered).length;
  return (
    <ol className="track" aria-label={`${answered} of ${track.length} questions answered`}>
      {track.map((item) => (
        <li
          key={item.position}
          className={`seg ${item.answered ? `done s-${scoreLevel(item.score)}` : item.position === currentPosition ? "current" : ""}`}
          title={`Question ${item.position}`}
        >
          {item.position}
        </li>
      ))}
    </ol>
  );
}
