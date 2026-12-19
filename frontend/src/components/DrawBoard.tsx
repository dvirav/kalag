import { Icon } from "../icons";
import type { Draw, Team } from "../types";
import { absencesByReason, tileColor, unitsWithPeople } from "../util";

export interface PersonLite {
  id: number;
  display_name: string;
  team_id: number | null;
  room_id: number | null;
}

interface Props {
  draw: Draw;
  people: Map<number, PersonLite>;
  teams: Team[];
  mode: "sector" | "team";
  picked?: number | null;
  onPick?: (personId: number) => void;
}

/** לוח התוצאה: לפי גזרה או לפי צוות. לחיצה על שם (אם onPick) — לבחירה להחלפה. */
export default function DrawBoard({ draw, people, teams, mode, picked, onPick }: Props) {
  const name = (id: number) => people.get(id)?.display_name ?? "?";
  const teamName = (id: number) => {
    const t = people.get(id)?.team_id;
    return teams.find((x) => x.id === t)?.name ?? null;
  };
  const clickable = !!onPick;

  const P = ({ id, stander, locked, showTeam, chip }: { id: number; stander: boolean; locked?: boolean; showTeam?: boolean; chip?: boolean }) => {
    const cls = (chip ? "pchip" : "p") + (stander ? " stander" : "") + (picked === id ? " picked" : "");
    const inner = (
      <>
        {stander && !chip && <span aria-hidden="true">★</span>}
        <span>{name(id)}</span>
        {showTeam && teamName(id) && <span className="team">{teamName(id)}</span>}
        {stander && <span className="sr-only" style={{ position: "absolute", width: 1, height: 1, overflow: "hidden", clip: "rect(0 0 0 0)" }}> עומד</span>}
        {locked && clickable && <Icon name="lock" size={14} className="lk" />}
      </>
    );
    return clickable ? (
      <button type="button" className={cls} onClick={() => onPick!(id)} aria-pressed={picked === id}>{inner}</button>
    ) : (
      <span className={cls}>{inner}</span>
    );
  };

  if (mode === "team") return <ByTeam draw={draw} people={people} teams={teams} name={name} />;

  return (
    <div className="result">
      {draw.sectors.map((s) => {
        const units = unitsWithPeople(draw, s);
        if (!units.some((u) => u.people.length || u.missing)) return null;
        const multi = units.length > 1;
        const color = tileColor(s.color);
        return (
          <section key={s.id} className="card" aria-label={s.name}>
            <div className="card-title">
              <span className="sq" style={{ background: color }}><Icon name={s.icon} size={16} /></span>
              {s.name}
            </div>
            {multi ? (
              <div className={"units-grid" + (units.length % 3 !== 0 && units.length % 2 === 0 ? " two" : units.length % 3 === 0 && units.length % 4 !== 0 ? " six" : "")}>
                {units.map((u) => (
                  <div key={u.key} className={"unit" + (s.scope === "all" && u.people.length > 3 ? " wide" : "")}>
                    <span className="ul">{(u.label ?? "").replace(/^חדר |^צוות /, "")}</span>
                    {u.people.map((a) => (
                      <P key={a.person_id} id={a.person_id} stander={a.is_stander} locked={a.locked} showTeam={s.scope === "all"} />
                    ))}
                    {u.missing > 0 && <span className="missing">חסר {u.missing}</span>}
                  </div>
                ))}
              </div>
            ) : (
              <div className="pchips">
                {units[0].people.map((a) => (
                  <P key={a.person_id} id={a.person_id} stander={a.is_stander} locked={a.locked} showTeam chip />
                ))}
                {units[0].missing > 0 && <span className="missing">חסר {units[0].missing}</span>}
              </div>
            )}
          </section>
        );
      })}

      {draw.free.length > 0 && (
        <section className="card" aria-label="פנויים">
          <div className="card-title">פנויים <span className="muted">· {draw.free.length}</span></div>
          <div className="pchips">
            {draw.free.map((id) => <P key={id} id={id} stander={false} showTeam chip />)}
          </div>
        </section>
      )}

      {draw.absences.length > 0 && (
        <section className="card" aria-label="לא משתתפים">
          <div className="card-title">לא משתתפים <span className="muted">· {draw.absences.length}</span></div>
          {absencesByReason(draw).map(([reason, ids]) => (
            <div key={reason} className="small"><b>{reason}:</b> {ids.map(name).join(", ")}</div>
          ))}
        </section>
      )}
    </div>
  );
}

function ByTeam({ draw, people, teams, name }: { draw: Draw; people: Map<number, PersonLite>; teams: Team[]; name: (id: number) => string }) {
  const what = new Map<number, { text: string; stander?: boolean; color?: string }>();
  for (const a of draw.assignments) {
    const s = draw.sectors.find((x) => x.id === a.sector_id);
    what.set(a.person_id, {
      text: (s?.name ?? "") + (a.unit_label && s?.scope !== "room" ? ` · ${a.unit_label}` : a.unit_label ? ` ${a.unit_label.replace(/^חדר /, "")}` : ""),
      stander: a.is_stander,
      color: s ? tileColor(s.color) : undefined,
    });
  }
  for (const id of draw.free) what.set(id, { text: "פנוי" });
  for (const ab of draw.absences) what.set(ab.person_id, { text: ab.reason });

  const ids = [...what.keys()];
  const groups = [...teams.map((t) => ({ id: t.id as number | null, name: t.name })), { id: null, name: "בלי צוות" }]
    .map((g) => ({ ...g, ids: ids.filter((id) => (people.get(id)?.team_id ?? null) === g.id).sort((a, b) => name(a).localeCompare(name(b), "he")) }))
    .filter((g) => g.ids.length);

  return (
    <div className="result">
      {groups.map((g) => (
        <section key={String(g.id)} className="card" aria-label={`צוות ${g.name}`}>
          <div className="card-title">צוות {g.name}</div>
          <div className="team-rows">
            {g.ids.map((id) => {
              const w = what.get(id)!;
              return (
                <div key={id} className="tr">
                  <span style={{ fontWeight: w.stander ? 700 : 400 }}>{name(id)}</span>
                  <span className="row" style={{ gap: 6, flexWrap: "nowrap" }}>
                    {w.color && <span className="dot" style={{ background: w.color }} />}
                    <span className={w.color ? "" : "muted"}>{w.text}</span>
                    {w.stander && <span className="badge" style={{ background: "var(--yellow)", color: "var(--yellow-ink)" }}>עומד</span>}
                  </span>
                </div>
              );
            })}
          </div>
        </section>
      ))}
    </div>
  );
}
