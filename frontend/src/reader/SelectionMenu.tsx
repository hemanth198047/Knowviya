import * as Menu from "@radix-ui/react-dropdown-menu";
import { ChevronDown } from "lucide-react";

export type Action = "standard" | "simple" | "example" | "diagram" | "quiz" | "note" | "difficult" | string;

const PRIMARY: [Action, string][] = [
  ["standard", "Explain"],
  ["simple", "Simply"],
  ["diagram", "Diagram"],
  ["quiz", "Quiz me"],
];
export const MORE: [Action, string][] = [
  ["detailed", "Explain in detail"],
  ["eli5", "Like I am five"],
  ["example", "Give examples"],
  ["analogy", "Give an analogy"],
  ["prerequisites", "What should I know first?"],
  ["steps", "Step by step"],
  ["why", "Why it matters"],
  ["note", "Add a note"],
  ["difficult", "Mark as difficult"],
];

export default function SelectionMenu({ anchor, onAction }: { anchor: DOMRect; onAction: (a: Action) => void }) {
  const style = {
    top: anchor.top > 110 ? anchor.top - 48 : anchor.bottom + 10,
    left: Math.min(Math.max(anchor.left + anchor.width / 2, 190), window.innerWidth - 190),
  };
  return (
    // keep the text selected while pressing a button
    <div className="selection-menu" style={style} role="toolbar" aria-label="Selection actions" onMouseDown={(e) => e.preventDefault()}>
      {PRIMARY.map(([action, label]) => (
        <button type="button" key={action} onClick={() => onAction(action)}>
          {label}
        </button>
      ))}
      <Menu.Root modal={false}>
        <Menu.Trigger aria-label="More actions">
          <ChevronDown size={16} />
        </Menu.Trigger>
        <Menu.Portal>
          <Menu.Content className="menu" sideOffset={6} onMouseDown={(e) => e.preventDefault()}>
            {MORE.map(([action, label]) => (
              <Menu.Item key={action} onSelect={() => onAction(action)}>
                {label}
              </Menu.Item>
            ))}
          </Menu.Content>
        </Menu.Portal>
      </Menu.Root>
    </div>
  );
}
