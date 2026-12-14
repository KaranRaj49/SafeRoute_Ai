import type { ReactNode } from "react";

export type BadgeTone = "neutral" | "teal" | "green" | "amber" | "red" | "blue";

const tones: Record<BadgeTone, string> = {
  neutral: "border-[#e2e8e7] bg-[#f7f9f8] text-[#667775]",
  teal: "border-[#cce3df] bg-[#edf7f5] text-[#247366]",
  green: "border-[#cde7d9] bg-[#edf8f1] text-[#28754e]",
  amber: "border-[#f0dfbc] bg-[#fff8e9] text-[#a36d16]",
  red: "border-[#f0d2d0] bg-[#fff1f0] text-[#a64640]",
  blue: "border-[#d5e1ef] bg-[#f0f5fb] text-[#56759a]",
};

export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: BadgeTone }) {
  return (
    <span className={`inline-flex min-h-6 items-center gap-1.5 rounded-md border px-2 py-0.5 text-[10px] font-bold tracking-[0.03em] ${tones[tone]}`}>
      {children}
    </span>
  );
}
