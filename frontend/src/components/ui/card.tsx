import type { HTMLAttributes } from "react";

export function Card({ className = "", ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <section
      className={`rounded-xl border border-[#e5eaea] bg-white shadow-[0_2px_10px_rgba(25,48,47,0.025)] ${className}`}
      {...props}
    />
  );
}
