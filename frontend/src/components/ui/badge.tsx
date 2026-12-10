import type { HTMLAttributes } from "react";
import { cn } from "../../lib/utils";

export function Badge({ className, ...props }: HTMLAttributes<HTMLSpanElement>) {
  return <span className={cn("inline-flex items-center gap-2 rounded-full border border-lime-300/25 bg-lime-300/[0.07] px-2.5 py-1 text-[11px] font-medium text-lime-200", className)} {...props} />;
}
