import { Sparkles } from "lucide-react";

export function BrandMark({ size = 19 }: { size?: number }) {
  return (
    <span className="brand-icon" aria-hidden="true">
      <Sparkles size={size} />
    </span>
  );
}

export const APP_NAME = "Interview Prep";
