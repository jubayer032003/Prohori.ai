import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { cn } from "../../lib/utils";

type ButtonVariant = "primary" | "secondary" | "danger" | "ghost";
type ButtonSize = "sm" | "md";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  icon?: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "border border-brand/40 bg-brand text-brand-contrast hover:brightness-110 font-semibold shadow-sm",
  secondary:
    "border border-border-subtle bg-surface-secondary text-ink-primary hover:border-border-strong hover:bg-surface-elevated",
  danger:
    "border border-red-500/40 bg-red-500/15 text-tone-danger hover:bg-red-500/25 font-medium",
  ghost:
    "border border-transparent bg-transparent text-ink-secondary hover:bg-surface-secondary hover:text-ink-primary",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "px-2.5 py-1.5 text-xs gap-1.5",
  md: "px-3.5 py-2 text-xs sm:text-sm gap-2",
};

export function Button({
  variant = "secondary",
  size = "md",
  loading = false,
  disabled,
  icon,
  children,
  className,
  type = "button",
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={cn(
        "inline-flex items-center justify-center rounded-md transition whitespace-nowrap",
        "disabled:cursor-not-allowed disabled:opacity-55 disabled:saturate-50",
        VARIANT_CLASSES[variant],
        SIZE_CLASSES[size],
        className,
      )}
      {...rest}
    >
      {loading ? <Loader2 className="size-3.5 animate-spin" aria-hidden="true" /> : icon}
      {children}
    </button>
  );
}
