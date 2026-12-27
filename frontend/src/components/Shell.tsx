import { ChartNoAxesColumn, Layers, Library, LogOut, SunMoon } from "lucide-react";
import type { ReactNode } from "react";
import { useTheme } from "../theme";
import type { User } from "../types";
import { Brand, IconButton } from "./ui";

const PLACES = [
  { href: "#/", label: "Library", icon: Library },
  { href: "#/review", label: "Review", icon: Layers },
  { href: "#/progress", label: "Progress", icon: ChartNoAxesColumn },
];

type Props = { user: User; current: string; onSignOut: () => void; children: ReactNode };

/** Navigation shared by every screen except the reader. */
export default function Shell({ user, current, onSignOut, children }: Props) {
  const [theme, nextTheme] = useTheme();
  return (
    <div className="shell">
      <nav className="rail" aria-label="Main">
        <Brand />
        <ul>
          {PLACES.map(({ href, label, icon: Icon }) => (
            <li key={href}>
              <a href={href} aria-current={current === href ? "page" : undefined}>
                <Icon size={19} aria-hidden />
                {label}
              </a>
            </li>
          ))}
        </ul>
        <div className="rail-foot">
          <span className="avatar" aria-hidden>
            {user.name.slice(0, 1).toUpperCase()}
          </span>
          <span className="user-name">{user.name}</span>
          <IconButton label={`Reading theme: ${theme}`} onClick={nextTheme}>
            <SunMoon size={17} />
          </IconButton>
          <IconButton label="Sign out" onClick={onSignOut}>
            <LogOut size={17} />
          </IconButton>
        </div>
      </nav>
      <main className="content">{children}</main>
    </div>
  );
}
