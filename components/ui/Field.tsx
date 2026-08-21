import { cn } from "@/lib/utils";
import { InputHTMLAttributes, SelectHTMLAttributes } from "react";

export function Label({ children }: { children: React.ReactNode }) {
  return <label className="label-caps mb-1.5 block">{children}</label>;
}

// A recessed, bordered field. Focus swaps the flat border colour for the
// accent, with a thin two-pixel ring — a clean, restrained focus state
// rather than an outer glow.
const fieldClass =
  "glass-input h-9 w-full rounded-md px-3 text-sm text-ink placeholder:text-faint " +
  "transition-shadow duration-150 ease-out " +
  "focus:outline-none focus:border-accent " +
  "focus:shadow-[inset_0_1px_2px_rgb(0_0_0/0.04),0_0_0_2px_rgb(var(--accent)/0.15)]";

export function Input(props: InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={cn(fieldClass, props.className)} />;
}

export function Select({
  className,
  children,
  ...props
}: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select {...props} className={cn(fieldClass, className)}>
      {children}
    </select>
  );
}
