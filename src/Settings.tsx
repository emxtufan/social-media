import { useEffect, useState } from "react";
import {
  Plus,
  Trash2,
  ArrowUpRight,
  Copy,
  Sparkles,
  Play,
  Pause,
  Building2,
  ShieldCheck,
  RefreshCw,
  KeyRound,
  Globe,
  Unplug,
} from "lucide-react";
import { Button, Icon, Modal, In, Ig, Avatar, Loading } from "./components/ui";
import { InstagramSetup, PlatformField } from "./Instagram";
import {
  admin,
  canEdit,
  me,
  date,
  wk,
  useList,
  api,
  action,
  toast,
  nav,
  type Account,
} from "./lib";
import { Generate } from "./Editor";
import { Title, Empty } from "./Content";
import { LegalLinks } from "./Auth";

function PageSetup({
  close,
  missingScope,
}: {
  close: () => void;
  missingScope: boolean;
}) {
  const local =
    me.local_setup ?? ["localhost", "127.0.0.1"].includes(location.hostname);
  const callback =
    me.linkedin_callback ||
    (local ? "http://localhost:5173" : location.origin) +
      "/api/auth/linkedin/callback";
  return (
    <Modal title="Pagină de companie" close={close}>
      <div className="hint">
        {missingScope
          ? "LinkedIn a refuzat permisiunile pentru pagini. Verifică drepturile aplicației în Auth."
          : me.org_notice ||
            "Conectarea paginilor nu este configurată pe acest server."}
      </div>
      <p>
        În{" "}
        <a
          className="link"
          href="https://www.linkedin.com/developers/apps"
          target="_blank"
          rel="noreferrer"
        >
          LinkedIn Developers ↗
        </a>
        , verifică <b>Auth → OAuth 2.0 scopes</b>. Pentru pagina firmei sunt
        necesare <code>rw_organization_admin</code> și{" "}
        <code>w_organization_social</code>. Evenimentele au permisiuni separate.
      </p>
      <p>
        Dacă ai deja ambele drepturi, poți folosi aceeași aplicație. Pentru o
        cerere nouă, creează o aplicație fără alte produse și selectează{" "}
        <b>Products → Community Management API → Request access</b> (Development
        Tier).
      </p>
      <div>
        <p>
          În <b>Auth → Authorized redirect URLs</b>, adaugă exact această
          adresă.
        </p>
        <div className="row">
          <code className="grow break-all">{callback}</code>
          <Icon
            title="Copiază adresa"
            onClick={() =>
              action(
                () => navigator.clipboard.writeText(callback),
                "Adresă copiată",
              )
            }
          >
            <Copy />
          </Icon>
        </div>
      </div>
      {local && (
        <p>
          După aprobare, deschide{" "}
          <b className="break-all">Configureaza-Pagini-LinkedIn.cmd</b> din
          Linktine. Introdu datele aplicației aprobate în consola locală.
          Închide serverul ESA și redeschide <b>Porneste.cmd</b>.
        </p>
      )}
      <p>
        Revino la <b>Pagină de companie</b>. Te autentifici cu profilul de
        administrator, apoi bifezi pagina firmei în ESA.
      </p>
    </Modal>
  );
}

export function Accounts({ accounts }: { accounts: Account[] }) {
  const [adding, show] = useState(false),
    [igSetup, showIg] = useState(false),
    [setup, showSetup] = useState<"missing" | "scope" | null>(null),
    [remove, ask] = useState<Account>(),
    [busy, wait] = useState(false);
  const pagesReady = me.org && !!me.linkedin_callback;
  const { data: pages = {} } = useList<Record<string, string>>(
    "/auth/linkedin/pages",
    admin() && pagesReady,
  );
  const [selected, choose] = useState<string[]>([]);
  useEffect(() => {
    const result = new URLSearchParams(location.hash.split("?")[1]).get(
      "result",
    );
    const msg: Record<string, string> = {
      ok: "Cont LinkedIn conectat.",
      ig_ok: "Cont Instagram conectat.",
      ig_invalid:
        "Autorizarea Instagram a expirat. Reia conectarea din acest spațiu.",
      ig_denied: "Autorizarea Instagram a fost anulată.",
      ig_wrong:
        "Ai ales un alt cont Instagram. Conexiunea inițială a rămas neschimbată.",
      ig_scope: "Instagram necesită permisiuni de bază și de publicare.",
      ig_error:
        "Verifică setările Instagram din Meta și tipul de cont profesional.",
      invalid: "Sesiune expirată sau invalidă. Reia conectarea.",
      error: "Conectarea nu a reușit. Verifică permisiunile și configurarea.",
      denied: "Autorizarea a fost refuzată.",
      empty:
        "LinkedIn nu a returnat pagini cu drept de publicare. Verifică rolul tău pe pagina firmei.",
      page_error:
        "Autorizarea paginilor a eșuat. Verifică accesul la Community Management API și permisiunile din Auth.",
    };
    if (result) {
      if (result === "page_scope" && admin()) showSetup("scope");
      if (["ig_scope", "ig_error"].includes(result) && admin()) showIg(true);
      if (msg[result])
        toast(msg[result], result !== "ok" && result !== "ig_ok");
      history.replaceState(null, "", "#/accounts");
    }
  }, []);
  async function connectInstagram(account?: string) {
    if (!me.instagram) {
      show(false);
      showIg(true);
      return;
    }
    wait(true);
    await action(async () => {
      const { url } = await api("/auth/instagram/start", "POST", { account });
      location.assign(url);
    });
    wait(false);
  }
  async function start(org: boolean, account?: string) {
    if (org && !pagesReady) {
      show(false);
      showSetup("missing");
      return;
    }
    wait(true);
    await action(async () => {
      const { url } = await api("/auth/linkedin/start", "POST", {
        org,
        account,
      });
      location.assign(url);
    });
    wait(false);
  }
  return (
    <>
      <Title text="Conturi conectate">
        {admin() && (
          <Button onClick={() => show(true)}>
            <Plus />
            Conectează un cont
          </Button>
        )}
      </Title>
      <div className="stack">
        {Object.keys(pages).length > 0 && (
          <div className="card padded stack">
            <h3>Selectează paginile autorizate</h3>
            {Object.entries(pages).map(([id, name]) => (
              <label key={id} className="row">
                <input
                  type="checkbox"
                  checked={selected.includes(id)}
                  onChange={(e) =>
                    choose(
                      e.target.checked
                        ? [...selected, id]
                        : selected.filter((v) => v !== id),
                    )
                  }
                />
                {name}
              </label>
            ))}
            <Button
              disabled={!selected.length}
              onClick={() =>
                action(
                  () => api("/auth/linkedin/pages", "POST", selected),
                  "Pagini conectate",
                )
              }
            >
              Conectează selecția
            </Button>
          </div>
        )}
        {admin() &&
          !accounts.some((a) => a.org) &&
          !Object.keys(pages).length && (
            <div className="card padded row wrap">
              <Building2 />
              <div className="grow">
                <h3>Publică în numele firmei</h3>
                <p className="muted">
                  {pagesReady
                    ? "Te autentifici cu profilul de administrator, apoi alegi pagina în ESA."
                    : "Pagina necesită acces separat la Community Management API."}
                </p>
              </div>
              <Button disabled={busy} onClick={() => start(true)}>
                Pagină de companie
                {pagesReady ? <ArrowUpRight /> : <KeyRound />}
              </Button>
            </div>
          )}
        {admin() &&
          !accounts.some((a) => a.provider === "instagram") &&
          !Object.keys(pages).length && (
            <div className="card padded row wrap">
              <Ig />
              <div className="grow">
                <h3>Instagram</h3>
                {me.instagram && (
                  <button className="link" onClick={() => showIg(true)}>
                    Setări Instagram
                  </button>
                )}
                <p className="muted">
                  Fotografii, carusele și Reels pentru conturi Business și
                  Creator.
                </p>
              </div>
              <Button
                variant="outline"
                disabled={busy}
                onClick={() => connectInstagram()}
              >
                {me.instagram
                  ? "Conectează Instagram"
                  : "Configurează Instagram"}
                {me.instagram ? <ArrowUpRight /> : <KeyRound />}
              </Button>
            </div>
          )}
        {!accounts.length && !Object.keys(pages).length && (
          <div className="card padded row wrap">
            <In />
            <div className="grow">
              {admin()
                ? "Publică în numele tău"
                : "Un administrator poate conecta un cont Instagram sau LinkedIn."}
            </div>
            {admin() && (
              <Button
                variant="outline"
                disabled={busy}
                onClick={() => start(false)}
              >
                Profil personal <ArrowUpRight />
              </Button>
            )}
          </div>
        )}
        {accounts.map((a) => (
          <div key={a.id} className="card padded stack">
            <div className="row wrap">
              <Avatar account={a} />
              <div className="grow">
                <h3>{a.name}</h3>
                <small>
                  {a.provider === "instagram"
                    ? "Instagram · Cont profesional"
                    : a.org
                      ? "LinkedIn · Pagină de companie"
                      : "LinkedIn · Profil personal"}
                </small>
              </div>
              <span className={"badge " + (a.active ? "PUBLISHED" : "FAILED")}>
                {a.active ? "Conectat" : "Necesită reconectare"}
              </span>
              {a.provider === "instagram" ? <Ig /> : <In />}
            </div>
            <div className="row wrap">
              <span>
                Conectat pe {date(a.connected, { dateStyle: "medium" })}
              </span>{" "}
              ·{" "}
              <span>Expiră pe {date(a.expires, { dateStyle: "medium" })}</span>
            </div>
            <small>Permisiuni · {a.scope}</small>
            {admin() && (
              <div className="row wrap">
                <Button
                  disabled={busy}
                  variant="outline"
                  onClick={() =>
                    a.provider === "instagram"
                      ? connectInstagram(a.id)
                      : start(a.org, a.id)
                  }
                >
                  <RefreshCw />
                  {a.provider === "instagram"
                    ? "Reconectează Instagram"
                    : a.org
                      ? "Reconectează pagina"
                      : "Reconectează profilul"}
                </Button>
                <Button variant="ghost" onClick={() => ask(a)}>
                  <Unplug />
                  Deconectează
                </Button>
                {a.provider === "instagram" && (
                  <button className="link" onClick={() => showIg(true)}>
                    Setări Instagram
                  </button>
                )}
              </div>
            )}
          </div>
        ))}
        {admin() && !me.linkedin && (
          <div className="hint row">
            <ShieldCheck />
            Profil personal ·{" "}
            {me.linkedin_notice ||
              "Integrarea pentru profiluri personale este dezactivată."}
          </div>
        )}
        <a href="#/disconnect" className="link">
          Cum deconectez un cont?
        </a>
      </div>
      {adding && (
        <Modal title="Conectează un cont" close={() => show(false)}>
          <Button disabled={busy} onClick={() => start(true)}>
            <Building2 />
            Pagină de companie
          </Button>
          <small>
            {pagesReady
              ? "După autentificarea administratorului, selectezi pagina în ESA."
              : "Vezi cum activezi accesul pentru paginile firmei."}
          </small>
          <Button
            variant="outline"
            disabled={busy}
            onClick={() => start(false)}
          >
            <In />
            Profil personal
          </Button>
          <Button
            variant="outline"
            disabled={busy}
            onClick={() => connectInstagram()}
          >
            <Ig /> Instagram
          </Button>
          {["Facebook", "TikTok", "YouTube", "X", "Threads"].map((x) => (
            <div className="row between muted" key={x}>
              {x}
              <small>În curând</small>
            </div>
          ))}
        </Modal>
      )}
      {igSetup && <InstagramSetup close={() => showIg(false)} />}
      {setup && (
        <PageSetup
          missingScope={setup === "scope"}
          close={() => showSetup(null)}
        />
      )}
      {remove && (
        <Modal
          title={"Deconectezi " + remove.name + "?"}
          close={() => ask(undefined)}
        >
          <p>
            Eliminăm autorizarea din ESA și oprim programările viitoare ale
            acestui cont.
          </p>
          <Button
            variant="destructive"
            onClick={() =>
              action(async () => {
                await api("/v1/accounts/" + remove.id, "DELETE");
                ask(undefined);
              }, "Cont deconectat")
            }
          >
            Deconectează
          </Button>
        </Modal>
      )}
    </>
  );
}
type Rule = {
  id: string;
  platform: string;
  brief: string;
  weekdays: number[];
  hour: string;
  due: string;
  result: string;
  enabled: boolean;
  last_post: string;
};
export function Automations() {
  const { data = [], isPending } = useList<Rule[]>(
    "/v1/automations",
    true,
    15000,
  );
  const [show, open] = useState(false),
    [ai, start] = useState(false),
    [days, choose] = useState([0, 2, 4]);
  return (
    <>
      <Title text="Automatizări">
        {canEdit() && (
          <Button variant="outline" onClick={() => start(true)}>
            <Sparkles />
            Generează acum
          </Button>
        )}
        {admin() && (
          <Button onClick={() => open(true)}>
            <Plus />
            Automatizare nouă
          </Button>
        )}
      </Title>
      <div className="stack">
        <div className="hint">
          Alegi zilele, ora și tema. Fiecare rulare creează un draft pentru
          revizuire. Doar postările confirmate merg la publicare.
        </div>
        {isPending ? (
          <Loading />
        ) : data.length ? (
          data.map((r) => (
            <div key={r.id} className="card padded stack">
              <h3 className="row">
                {r.platform === "instagram" ? <Ig /> : <In />}
                {r.brief}
              </h3>
              <div className="row between wrap">
                <div>
                  <p>
                    {r.weekdays.map((d) => wk[d]).join(", ")} · {r.hour} ·{" "}
                    {r.enabled
                      ? "Următoarea rulare pe " + date(r.due)
                      : "Oprită"}
                  </p>
                  <small>{r.result}</small>
                </div>
                {admin() && (
                  <div className="row">
                    {r.last_post && (
                      <a href={"#/editor/" + r.last_post} className="link">
                        Ultimul draft
                      </a>
                    )}
                    <Icon
                      title={r.enabled ? "Pauză" : "Activează"}
                      onClick={() =>
                        action(() =>
                          api("/v1/automations/" + r.id + "/toggle", "POST"),
                        )
                      }
                    >
                      {r.enabled ? <Pause /> : <Play />}
                    </Icon>
                    <Icon
                      title="Șterge automatizarea"
                      onClick={() =>
                        confirm("Ștergi această automatizare?") &&
                        action(() => api("/v1/automations/" + r.id, "DELETE"))
                      }
                    >
                      <Trash2 />
                    </Icon>
                  </div>
                )}
              </div>
            </div>
          ))
        ) : (
          <div className="card">
            <Empty text="Nu ai configurat încă o automatizare." />
          </div>
        )}
      </div>
      {ai && <Generate close={() => start(false)} />}
      {show && (
        <Modal title="Drafturi recurente" close={() => open(false)}>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              action(async () => {
                await api("/v1/automations", "POST", {
                  platform: f.get("platform"),
                  brief: f.get("brief"),
                  hour: f.get("hour"),
                  weekdays: days,
                });
                open(false);
              }, "Automatizare activată");
            }}
          >
            <PlatformField />
            <label>
              Ce vrei să scrie asistentul?
              <textarea
                name="brief"
                minLength={8}
                maxLength={1500}
                required
                placeholder="Idei practice de automatizare pentru firme mici, câte un exemplu diferit."
              />
            </label>
            <div className="row wrap">
              {wk.map((x, i) => (
                <Button
                  size="sm"
                  key={x}
                  variant={days.includes(i) ? "default" : "outline"}
                  onClick={() =>
                    choose(
                      days.includes(i)
                        ? days.filter((d) => d !== i)
                        : [...days, i].sort(),
                    )
                  }
                >
                  {x}
                </Button>
              ))}
            </div>
            <label>
              Ora generării · {me.timezone}
              <input type="time" required name="hour" defaultValue="09:00" />
            </label>
            <Button type="submit" disabled={!days.length || !me.model}>
              Activează generarea
            </Button>
          </form>
        </Modal>
      )}
    </>
  );
}
export function NewSpace({ close }: { close: () => void }) {
  return (
    <Modal title="Spațiu de lucru nou" close={close}>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          action(async () => {
            await api("/workspaces", "POST", { name: f.get("name") });
            history.replaceState(null, "", "/#/dashboard");
            location.reload();
          });
        }}
      >
        <label>
          Nume
          <input
            required
            maxLength={80}
            name="name"
            placeholder="Compania sau proiectul"
          />
        </label>
        <Button type="submit">Creează spațiul</Button>
      </form>
    </Modal>
  );
}
export function Settings() {
  const [space, open] = useState(false);
  const { data: team = [] } = useList<
    { name: string; email: string; id: string; role: string }[]
  >("/members", admin());
  const { data: logs = [] } = useList<
    { name: string; action: string; time: string }[]
  >("/audit", admin());
  return (
    <>
      <Title text="Setări">
        <Button onClick={() => open(true)}>
          <Plus />
          Spațiu nou
        </Button>
      </Title>
      <div className="stack">
        <div className="card padded row wrap">
          <Avatar name={me.name} />
          <div className="grow">
            <h3>{me.name}</h3>
            <small>
              {me.email} · {me.role} · {me.timezone}
            </small>
          </div>
          <Button
            variant="outline"
            onClick={() =>
              action(async () => {
                await api("/auth/logout", "POST");
                location.href = "/";
                location.reload();
              })
            }
          >
            Ieși din cont
          </Button>
        </div>
        {admin() && (
          <>
            <div className="card padded stack">
              <h3>Echipa spațiului</h3>
              {team.map((m) => (
                <div className="row wrap" key={m.id}>
                  <div className="grow">
                    <b>{m.name}</b> <small>{m.email}</small>
                  </div>
                  {m.role}
                  {m.role !== "Owner" &&
                    (m.role !== "Admin" || me.role === "Owner") && (
                      <Icon
                        title="Retrage accesul"
                        onClick={() =>
                          confirm(
                            "Retragi accesul acestui membru și oprești automatizările lui?",
                          ) && action(() => api("/members/" + m.id, "DELETE"))
                        }
                      >
                        <Trash2 />
                      </Icon>
                    )}
                </div>
              ))}
              <form
                className="row wrap"
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = e.currentTarget;
                  action(async () => {
                    await api(
                      "/members",
                      "POST",
                      Object.fromEntries(new FormData(form)),
                    );
                    form.reset();
                  }, "Membru adăugat");
                }}
              >
                <input
                  required
                  name="email"
                  placeholder="Emailul unui cont ESA existent"
                  type="email"
                  className="grow"
                />
                <select name="role">
                  <option>Viewer</option>
                  <option>Editor</option>
                  {me.role === "Owner" && <option>Admin</option>}
                </select>
                <Button type="submit">Adaugă</Button>
              </form>
            </div>
            <div className="card padded stack">
              <h3>Jurnal de activitate</h3>
              {logs.map((l, i) => (
                <div key={i} className="row between wrap">
                  <span>
                    {l.action} · {l.name}
                  </span>
                  <small>{date(l.time)}</small>
                </div>
              ))}
            </div>
          </>
        )}
        <LegalLinks />
      </div>
      {space && <NewSpace close={() => open(false)} />}
    </>
  );
}
type Key = {
  id: string;
  name: string;
  scopes: string[];
  used: string;
  expires: string;
};
export function Integrations() {
  const { data: keys = [] } = useList<Key[]>("/v1/api-keys", admin());
  const { data: hooks = [] } = useList<
    { id: string; host: string; last: string }[]
  >("/v1/webhooks", admin());
  const [adding, open] = useState(false),
    [value, reveal] = useState("");
  function revoke(path: string) {
    if (confirm("Revoci acest acces?"))
      action(() => api(path, "DELETE"), "Acces revocat");
  }
  return (
    <>
      <Title text="API & Integrări">
        <a
          className="link row"
          href="/api/docs"
          target="_blank"
          rel="noreferrer"
        >
          Swagger
          <ArrowUpRight />
        </a>
      </Title>
      {admin() ? (
        <div className="stack">
          <div className="card padded stack">
            <div className="row between wrap">
              <h3 className="row">
                <KeyRound />
                Chei API
              </h3>
              <Button onClick={() => open(true)}>
                <Plus />
                Cheie nouă
              </Button>
            </div>
            <small>
              Cheile aparțin spațiului curent. Pentru generare de drafturi sunt
              suficiente permisiunile de citire și generare.
            </small>
            {keys.map((k) => (
              <div key={k.id} className="row">
                <div className="grow">
                  <b>{k.name}</b>
                  <p>{k.scopes.join(", ")}</p>
                  <small>
                    Expiră {date(k.expires)} · Ultima utilizare {date(k.used)}
                  </small>
                </div>
                <Icon
                  title="Revocă"
                  onClick={() => revoke("/v1/api-keys/" + k.id)}
                >
                  <Trash2 />
                </Icon>
              </div>
            ))}
          </div>
          <div className="card padded stack">
            <h3 className="row">
              <Globe />
              Webhooks
            </h3>
            {me.hooks ? (
              <form
                className="row wrap"
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = e.currentTarget;
                  action(async () => {
                    const data = await api(
                      "/v1/webhooks",
                      "POST",
                      Object.fromEntries(new FormData(form)),
                    );
                    reveal(data.secret);
                    form.reset();
                  });
                }}
              >
                <input
                  required
                  type="url"
                  name="url"
                  className="grow"
                  placeholder="https://…"
                />
                <Button type="submit">Adaugă</Button>
              </form>
            ) : (
              <small>
                Administratorul poate aproba domenii HTTPS pe server pentru
                notificările de stare.
              </small>
            )}
            {hooks.map((h) => (
              <div key={h.id} className="row between">
                <span>
                  {h.host} · {h.last || "Fără livrări"}
                </span>
                <Icon
                  title="Șterge webhook"
                  onClick={() => revoke("/v1/webhooks/" + h.id)}
                >
                  <Trash2 />
                </Icon>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <p>
          Administrarea integrărilor este disponibilă pentru Owner și Admin.
        </p>
      )}
      {adding && (
        <Modal title="Cheie API nouă" close={() => open(false)}>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              action(async () => {
                const data = await api("/v1/api-keys", "POST", {
                  name: f.get("name"),
                  days: Number(f.get("days")),
                  scopes: f.getAll("scope"),
                });
                open(false);
                reveal(data.key);
              });
            }}
          >
            <label>
              Nume
              <input name="name" required maxLength={80} />
            </label>
            <label>
              Valabilitate în zile
              <input
                type="number"
                defaultValue={30}
                min={1}
                max={365}
                name="days"
                required
              />
            </label>
            {["read", "write", "generate", "publish"].map((s, i) => (
              <label className="row" key={s}>
                <input
                  type="checkbox"
                  name="scope"
                  value={s}
                  defaultChecked={i === 0}
                />
                {
                  [
                    "Citire",
                    "Scriere drafturi",
                    "Generare AI",
                    "Publicare și programare",
                  ][i]
                }
              </label>
            ))}
            <Button type="submit">Generează cheia</Button>
          </form>
        </Modal>
      )}
      {value && (
        <Modal title="Copiază secretul acum" close={() => reveal("")}>
          <p>Va fi afișat o singură dată.</p>
          <code className="hint break-all">{value}</code>
          <Button
            onClick={() =>
              action(() => navigator.clipboard.writeText(value), "Copiat")
            }
          >
            <Copy />
            Copiază
          </Button>
        </Modal>
      )}
    </>
  );
}
