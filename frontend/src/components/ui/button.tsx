import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import type { ButtonHTMLAttributes } from "react";
import { cn } from "../../lib/utils";

const buttonVariants = cva(
  "inline-flex min-h-10 items-center justify-center gap-2 whitespace-nowrap rounded-[8px] px-4 text-sm font-semibold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#c6f15a] disabled:pointer-events-none disabled:opacity-45",
  {
    variants: {
      variant: {
      default: "bg-[#c6f15a] text-[#17200e] hover:bg-[#d7f58e]",
        outline: "border border-white/15 bg-transparent text-[#eef1e8] hover:border-white/30 hover:bg-white/[0.04]",
        ghost: "text-[#bdc3b9] hover:bg-white/[0.05] hover:text-white",
        danger: "bg-red-400/10 text-red-200 hover:bg-red-400/20",
      },
      size: { default: "", sm: "min-h-8 px-3 text-xs", icon: "size-10 p-0" },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof buttonVariants> & { asChild?: boolean };

export function Button({ className, variant, size, asChild = false, ...props }: ButtonProps) {
  const Component = asChild ? Slot : "button";
  return <Component className={cn(buttonVariants({ variant, size, className }))} {...props} />;
}
