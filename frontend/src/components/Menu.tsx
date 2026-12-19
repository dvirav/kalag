import { useState } from "react";
import { Link } from "react-router-dom";
import { Icon } from "../icons";

export function MenuButton() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button className="icon-btn" aria-label="תפריט" onClick={() => setOpen(true)}>
        <Icon name="menu" />
      </button>
      {open && (
        <div className="sheet-bg" onClick={() => setOpen(false)}>
          <nav className="sheet" onClick={(e) => e.stopPropagation()} aria-label="ניווט">
            <Link className="menu-item" to="/" onClick={() => setOpen(false)}><Icon name="dice" />מסדר היום</Link>
            <Link className="menu-item" to="/history" onClick={() => setOpen(false)}><Icon name="history" />היסטוריה והוגנות</Link>
            <Link className="menu-item" to="/important" onClick={() => setOpen(false)}><Icon name="list" />דגשים למסדר</Link>
            <Link className="menu-item" to="/roster" onClick={() => setOpen(false)}><Icon name="users" />רשימה והגדרות</Link>
            <button className="btn" onClick={() => setOpen(false)}>סגור</button>
          </nav>
        </div>
      )}
    </>
  );
}
