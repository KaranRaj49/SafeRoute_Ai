import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cn } from "../../lib/utils";

type ButtonVariant = "primary" | "secondary" | "ghost";
type ButtonSize = "sm" | "md";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  icon?: ReactNode;
}

const variants: Record<ButtonVariant, string> = {
  primary: "bg-[#123b3a] text-white shadow-sm hover:bg-[#184d4b] focus-visible:ring-[#58a69b]",
  secondary:
    "border border-[#dce3e3] bg-white text-[#294342] shadow-sm hover:bg-[#f7faf9] focus-visible:ring-[#7aaca4]",
  ghost: "text-[#637574] hover:bg-[#f1f5f4] hover:text-[#203937] focus-visible:ring-[#7aaca4]",
};

const sizes: Record<ButtonSize, string> = {
  sm: "min-h-9 gap-2 px-3 text-xs",
  md: "min-h-10 gap-2.5 px-4 text-sm",
};

export function Button({
  variant = "secondary",
  size = "md",
  icon,
  className = "",
  children,
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      className={cn("inline-flex items-center justify-center rounded-lg font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50", variants[variant], sizes[size], className)}
      type={type}
      {...props}
    >
      {icon}
      {children}
    </button>
  );
}
