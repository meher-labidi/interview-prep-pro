import type { ReactNode } from "react";

export function Alert({ kind, children }: { kind: "error" | "success"; children: ReactNode }) {
  return (
    <div className={`msg msg-${kind}`} role={kind === "error" ? "alert" : "status"}>
      {children}
    </div>
  );
}
