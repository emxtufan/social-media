import * as Dialog from "@radix-ui/react-dialog";
import { cva, type VariantProps } from "class-variance-authority";
import { twMerge } from "tailwind-merge";
import { clsx } from "clsx";
import {
  X,
  LoaderCircle,
  CheckCircle2,
  AlertCircle,
  Instagram,
} from "lucide-react";
import {
  forwardRef,
  useState,
  useEffect,
  type ButtonHTMLAttributes,
  type ReactNode,
} from "react";
import { initials, type Account, type Post, statuses } from "../../lib";
const variants = cva(
  "btn inline-flex items-center justify-center gap-2 whitespace-nowrap font-medium transition-colors disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        default: "primary",
        outline: "outline-btn",
        ghost: "ghost",
        destructive: "danger",
      },
      size: { default: "normal", sm: "small", icon: "icon" },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);
export const Button = forwardRef<
  HTMLButtonElement,
  ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof variants>
>(({ variant, size, className, type = "button", ...props }, ref) => (
  <button
    type={type}
    className={twMerge(clsx(variants({ variant, size }), className))}
    {...props}
    ref={ref}
  />
));
export function Icon({
  title,
  children,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <Button
      size="icon"
      variant="ghost"
      title={title}
      aria-label={title}
      {...rest}
    >
      {children}
    </Button>
  );
}
export function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  return (
    <Dialog.Root open onOpenChange={(v) => !v && close()}>
      <Dialog.Portal>
        <Dialog.Overlay className="overlay" />
        <Dialog.Content className="modal card" aria-describedby={undefined}>
          <div className="row between">
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close asChild>
              <Icon title="Închide" onClick={close}>
                <X />
              </Icon>
            </Dialog.Close>
          </div>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
export function Toaster() {
  const [msg, set] = useState<{ message: string; bad: boolean }>();
  useEffect(() => {
    let id: number;
    const on = (e: Event) => {
      set((e as CustomEvent).detail);
      clearTimeout(id);
      id = window.setTimeout(() => set(undefined), 4800);
    };
    window.addEventListener("esa", on);
    return () => {
      window.removeEventListener("esa", on);
      clearTimeout(id);
    };
  }, []);
  return msg ? (
    <div role="status" className={"toast row " + (msg.bad ? "bad" : "")}>
      {msg.bad ? <AlertCircle /> : <CheckCircle2 />}
      {msg.message}
    </div>
  ) : null;
}
export function Loading() {
  return (
    <div className="row justify-center p-8 muted">
      <LoaderCircle className="animate-spin" />
      Se încarcă…
    </div>
  );
}
export function Brand() {
  return (
    <div className="brand row">
      <img src="/esa.svg" alt="" width="34" height="34" />
      <span>
        ESA <b>Social Manager</b>
      </span>
    </div>
  );
}
export function In() {
  return (
    <span className="linkedin" aria-label="LinkedIn">
      in
    </span>
  );
}
export function Ig() {
  return (
    <span className="instagram-icon" aria-label="Instagram">
      <Instagram size={18} />
    </span>
  );
}
export function Avatar({
  account,
  name,
}: {
  account?: Account;
  name?: string;
}) {
  return (
    <span className="avatar">
      {account?.photo ? (
        <img src={account.photo} alt="" />
      ) : (
        initials(
          account?.provider === "instagram"
            ? account.name.replace(/^@/, "").replace(/[._]+/g, " ")
            : account?.name || name || "ESA",
        )
      )}
    </span>
  );
}
export function Badge({ post }: { post: Post }) {
  return (
    <span className={"badge " + post.status}>{statuses[post.status]}</span>
  );
}
