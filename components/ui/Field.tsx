import { cn } from "@/lib/utils";
import { InputHTMLAttributes, SelectHTMLAttributes } from "react";

export function Label({ children }: { children: React.ReactNode }) {
  return <label className="label-caps mb-1.5 block">{children}</label>;
}

// Recessed glass — "carved in" rather than floating up, per the glass-input
// tier in globals.css. Focus swaps the flat border-colour change for an
// accent-coloured outer glow ring, so typing into a field feels like it lit
// up rather than just changed colour.
const fieldClass =
  "glass-input h-9 w-full rounded-xl px-3 text-sm text-ink placeholder:text-faint " +
  "transition-shadow duration-150 ease-out " +
  "focus:outline-none focus:border-[rgb(var(--accent)/0.5)] " +
  "focus:shadow-[inset_0_1px_3px_rgb(22_24_23/0.06),0_0_0_3px_rgb(var(--accent)/0.18)]";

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
