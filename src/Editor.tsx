import { useRef, useState, useEffect, type ReactNode } from "react";
import {
  Images,
  Video,
  FileText,
  Link2,
  Smile,
  Monitor,
  Smartphone,
  Globe2,
  ThumbsUp,
  MessageSquare,
  Repeat2,
  Send,
  CalendarClock,
  Save,
  Check,
  X,
  LoaderCircle,
  CloudCheck,
  Sparkles,
  ChevronLeft,
} from "lucide-react";
import { Avatar, Button, Icon, Modal, In, Ig, Badge } from "./components/ui";
import { InstagramPreview, PlatformField } from "./Instagram";
import {
  me,
  action,
  api,
  local,
  nav,
  refresh,
  toast,
  utc,
  date,
  canEdit,
  editable,
  useList,
  type Account,
  type Media,
  type Post,
} from "./lib";
export function Generate({ close }: { close: () => void }) {
  const [brief, set] = useState(""),
    [busy, wait] = useState(false);
  return (
    <Modal title="Generează un draft" close={close}>
      <form
        className="stack"
        onSubmit={async (e) => {
          e.preventDefault();
          const platform = new FormData(e.currentTarget).get("platform");
          wait(true);
          await action(async () => {
            const p = await api<Post>("/v1/generate", "POST", {
              brief,
              platform,
            });
            close();
            await refresh();
            nav("editor/" + p.id);
          }, "Draft generat. Verifică textul.");
          wait(false);
        }}
      >
        <PlatformField />
        <label>
          Subiect, public și ton
          <textarea
            required
            minLength={8}
            maxLength={1500}
            placeholder="Explică unui antreprenor cum să aleagă primul proces pe care îl automatizează. Ton direct, cu un exemplu."
            value={brief}
            onChange={(e) => set(e.target.value)}
          />
        </label>
        <p className="muted">
          {me.model
            ? "Model configurat · " + me.model
            : "Generatorul necesită configurare pe server."}{" "}
          Textul se salvează în Drafturi pentru revizuire.
        </p>
        <Button type="submit" disabled={!me.model || busy}>
          {busy ? <LoaderCircle className="animate-spin" /> : <Sparkles />}
          {busy ? "Se generează…" : "Generează draft"}
        </Button>
      </form>
    </Modal>
  );
}
export function Gallery({
  media,
  remove,
}: {
  media: Media[];
  remove?: (id: string) => void;
}) {
  return media.length ? (
    <div className={"gallery " + (remove ? "files" : "")}>
      {media.map((m) => (
        <div key={m.id}>
          {m.kind === "image" ? (
            <img src={m.url} alt={m.name} />
          ) : m.kind === "video" ? (
            <video controls src={m.url} />
          ) : (
            <a href={m.url} className="row p-3">
              <FileText />
              {m.name}
            </a>
          )}
          {remove && (
            <Icon title="Elimină" onClick={() => remove(m.id)}>
              <X />
            </Icon>
          )}
        </div>
      ))}
    </div>
  ) : null;
}
export function History({ id, close }: { id: string; close: () => void }) {
  const { data = [] } = useList<
    { status: string; start: string; detail: string; code: number }[]
  >("/v1/posts/" + id + "/attempts");
  return (
    <Modal title="Istoricul publicării" close={close}>
      {data.length ? (
        data.map((v, i) => (
          <div className="stack tight" key={i}>
            <div className="row">
              <Badge post={v as unknown as Post} />
              {date(v.start)}
            </div>
            {v.detail} {v.code ? "HTTP " + v.code : ""}
          </div>
        ))
      ) : (
        <p>Fără încercări de publicare.</p>
      )}
    </Modal>
  );
}
export function Editor({
  post,
  accounts,
}: {
  post?: Post;
  accounts: Account[];
}) {
  const instagramDraft = post
    ? post.platform === "instagram"
    : location.hash === "#/editor?platform=instagram" &&
      me.instagram !== undefined;
  const [saved, setSaved] = useState(post),
    [destination, select] = useState(
      post?.account ?? (instagramDraft ? "ig-draft" : ""),
    );
  const account = destination === "ig-draft" ? "" : destination;
  const [body, set] = useState(post?.body || ""),
    [media, files] = useState<Media[]>(post?.media || []);
  const [busy, wait] = useState(false),
    [saving, saveState] = useState(""),
    [modal, open] = useState(""),
    [mobile, device] = useState(false),
    [link, setLink] = useState("");
  const [time, when] = useState(local(post?.scheduled || Date.now() + 3600000));
  const [picked, pick] = useState(false);
  const input = useRef<HTMLInputElement>(null),
    area = useRef<HTMLTextAreaElement>(null);
  const current = useRef(post),
    queue = useRef(Promise.resolve()),
    touched = useRef(false),
    mounted = useRef(true);
  const selected = accounts.find((a) => a.id === account);
  const instagram =
    destination === "ig-draft" ||
    selected?.provider === "instagram" ||
    (!selected && !!account && instagramDraft);
  const network = instagram ? "Instagram" : "LinkedIn";
  const count = [...body].length;
  const igProblem = instagram
    ? count > 2200
      ? "Scurtează descrierea la cel mult 2.200 de caractere."
      : media.some((m) => m.kind === "document" || m.mime === "image/gif")
        ? "Elimină fișierele PDF și GIF pentru Instagram."
        : !media.length
          ? "Adaugă o fotografie JPG sau PNG, un carusel sau un Reel MP4."
          : !me.instagram
            ? "Configurează Instagram în Conturi conectate."
            : ""
    : "";
  const locked = !canEdit() || (!!post && !editable(post));
  const scheduled = post?.status === "SCHEDULED";
  const content = {
    body,
    account: account || null,
    platform: instagram ? "instagram" : "linkedin",
    media: media.map((m) => m.id),
  };
  const fingerprint = JSON.stringify(content);
  const previous = useRef(
    post ? JSON.stringify({ ...content, account: post.account }) : fingerprint,
  );
  const latest = useRef(content);
  latest.current = content;
  function persist() {
    const exec = async () => {
      const payload = latest.current;
      const hash = JSON.stringify(payload);
      if (previous.current === hash && current.current) return;
      if (!payload.body.trim() && !payload.media.length && !current.current)
        throw Error("Adaugă text sau un fișier.");
      saveState("Se salvează…");
      const p = current.current;
      const result = await api<Post>(
        "/v1/posts" + (p ? "/" + p.id : ""),
        p ? "PATCH" : "POST",
        { ...payload, revision: p?.revision },
      );
      previous.current = hash;
      current.current = result;
      setSaved(result);
      saveState("Salvat");
      if (!p && mounted.current && location.hash.split("?")[0] === "#/editor")
        history.replaceState(null, "", "#/editor/" + result.id);
      void refresh();
    };
    const task = queue.current.then(exec);
    queue.current = task.catch(() => saveState("Nesalvat"));
    return task;
  }
  useEffect(() => {
    if (
      !touched.current ||
      locked ||
      scheduled ||
      (!body.trim() && !media.length && !current.current)
    )
      return;
    const id = setTimeout(
      () => persist().catch((e) => toast(e.message, true)),
      850,
    );
    return () => clearTimeout(id);
  }, [fingerprint]);
  useEffect(() => {
    mounted.current = true;
    const guard = (e: BeforeUnloadEvent) => {
      if (
        touched.current &&
        previous.current !== JSON.stringify(latest.current)
      ) {
        e.preventDefault();
        e.returnValue = true;
      }
    };
    window.addEventListener("beforeunload", guard);
    return () => {
      mounted.current = false;
      window.removeEventListener("beforeunload", guard);
      if (
        !locked &&
        !scheduled &&
        touched.current &&
        previous.current !== JSON.stringify(latest.current) &&
        (latest.current.body.trim() ||
          latest.current.media.length ||
          current.current)
      )
        persist().catch((e) => toast(e.message, true));
    };
  }, []);
  function change(text: string) {
    if ([...text].length > 3000) {
      toast("Limita este de 3.000 de caractere.", true);
      return;
    }
    touched.current = true;
    set(text);
  }
  function insert(text: string) {
    const a = area.current,
      pos = a?.selectionStart ?? body.length;
    change(body.slice(0, pos) + text + body.slice(a?.selectionEnd ?? pos));
    pick(false);
    requestAnimationFrame(() => {
      a?.focus();
      a?.setSelectionRange(pos + text.length, pos + text.length);
    });
  }
  async function upload(list: FileList | null) {
    if (!list?.length) return;
    const batch = Array.from(list);
    if (
      instagram &&
      batch.some(
        (f) => !["image/png", "image/jpeg", "video/mp4"].includes(f.type),
      )
    ) {
      toast("Instagram acceptă JPG, PNG și MP4.", true);
      return;
    }
    if (
      media.length + batch.length > 20 ||
      (media.length + batch.length > 1 &&
        (media.some((m) => m.kind !== "image") ||
          batch.some((f) => !f.type.startsWith("image/"))))
    ) {
      toast("Alege maximum 20 de imagini, un PDF sau un videoclip.", true);
      return;
    }
    wait(true);
    await action(async () => {
      for (const file of batch) {
        const data = new FormData();
        data.append("file", file);
        const result = await api<Media>("/v1/media/upload", "POST", data);
        touched.current = true;
        files((old) => [...old, result]);
      }
    });
    wait(false);
  }
  async function finish(mode: string) {
    wait(true);
    await action(
      async () => {
        if (!scheduled || mode === "save") await persist();
        const p = current.current!;
        if (mode !== "save") {
          await api("/v1/posts/" + p.id + "/" + mode, "POST", {
            revision: p.revision,
            content: scheduled ? content : undefined,
            when: mode === "schedule" ? utc(time) : undefined,
          });
          touched.current = false;
          open("");
          nav("scheduled");
        } else {
          nav(scheduled ? "scheduled" : "drafts");
        }
      },
      mode === "save"
        ? "Postare salvată"
        : mode === "schedule"
          ? "Postare programată"
          : "Postarea a intrat în coada de publicare.",
    );
    wait(false);
  }
  const tools: [string, ReactNode, string][] = [
    [
      "Imagini",
      <Images />,
      instagram ? "image/png,image/jpeg" : "image/png,image/jpeg,image/gif",
    ],
    ["Video", <Video />, "video/mp4"],
    ["PDF", <FileText />, "application/pdf"],
  ];
  const able = selected?.active && !igProblem && (body.trim() || media.length);
  return (
    <>
      <div className="row between wrap page-title">
        <div className="row">
          <Icon
            title="Înapoi"
            onClick={() => nav(scheduled ? "scheduled" : "drafts")}
          >
            <ChevronLeft />
          </Icon>
          <h1>
            {post
              ? locked
                ? "Detalii postare"
                : "Editează postarea"
              : "Creează postare"}
          </h1>
        </div>
        {saved && <Badge post={saved} />}
      </div>
      <div className="editor-grid">
        <div className="stack">
          {post?.error && <div className="hint">{post.error}</div>}
          {post?.generated && (
            <div className="hint row">
              <Sparkles />
              Draft generat cu AI. Verifică informațiile înainte de publicare.
            </div>
          )}
          <div className="card composer">
            <div className="row between padded">
              <div className="row grow">
                {instagram ? <Ig /> : <In />}
                {accounts.length || me.instagram !== undefined ? (
                  <select
                    aria-label="Publică în numele"
                    disabled={locked || busy}
                    value={destination}
                    onChange={(e) => {
                      touched.current = true;
                      select(e.target.value);
                    }}
                  >
                    <option value="">Alege pagina sau profilul</option>
                    {me.instagram !== undefined && (
                      <option value="ig-draft">
                        Instagram · Draft fără cont
                      </option>
                    )}
                    {account && !selected && (
                      <option value={account}>
                        {network} · Cont deconectat
                      </option>
                    )}
                    {accounts.map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.name} ·{" "}
                        {a.provider === "instagram"
                          ? "Instagram"
                          : a.org
                            ? "Pagină de companie"
                            : "Profil personal"}
                        {a.active ? "" : " · Reconectare"}
                      </option>
                    ))}
                  </select>
                ) : (
                  <button className="link" onClick={() => nav("accounts")}>
                    Conectează un cont
                  </button>
                )}
              </div>
              {saving && (
                <small className="row">
                  <CloudCheck />
                  {saving}
                </small>
              )}
            </div>
            <textarea
              disabled={locked || busy}
              ref={area}
              value={body}
              onChange={(e) => change(e.target.value)}
              placeholder={
                instagram
                  ? "Scrie descrierea pentru Instagram…"
                  : "Ce vrei să împărtășești?"
              }
              aria-label="Textul postării"
            />
            <Gallery
              media={media}
              remove={
                locked || busy
                  ? undefined
                  : (id) => {
                      touched.current = true;
                      files(media.filter((m) => m.id !== id));
                    }
              }
            />
            {!locked && (
              <div className="row between padded tools">
                <input
                  hidden
                  type="file"
                  ref={input}
                  onChange={(e) => {
                    void upload(e.target.files);
                    e.target.value = "";
                  }}
                />
                <div className="row tight">
                  {tools
                    .filter(([title]) => !instagram || title !== "PDF")
                    .map(([title, icon, accept]) => (
                      <Icon
                        key={title}
                        title={title}
                        disabled={busy}
                        onClick={() => {
                          const f = input.current!;
                          f.accept = accept;
                          f.multiple = title === "Imagini";
                          f.click();
                        }}
                      >
                        {icon}
                      </Icon>
                    ))}
                  <Icon title="Link" onClick={() => open("link")}>
                    <Link2 />
                  </Icon>
                  <Icon title="Emoji" onClick={() => pick(!picked)}>
                    <Smile />
                  </Icon>
                </div>
                <small className={instagram && count > 2200 ? "error" : ""}>
                  {count} / {instagram ? 2200 : 3000}
                </small>
              </div>
            )}
            {picked && (
              <div className="row wrap padded">
                {Array.from("😀😄😊🤝👏👍🎯💡🚀✨📈✅📌🔎💬🌱⚡📣💻🔥").map(
                  (e) => (
                    <button key={e} onClick={() => insert(e)}>
                      {e}
                    </button>
                  ),
                )}
              </div>
            )}
          </div>
          {!locked && (
            <>
              {instagram && (
                <div className="hint" role="status">
                  {igProblem ||
                    (media.length > 1
                      ? "Carusel · Imaginile vor apărea în ordinea încărcării. Folosește același format pentru fiecare."
                      : media[0]?.kind === "video"
                        ? "Reel · MP4 de 3 secunde–15 minute. Format recomandat 9:16."
                        : "Fotografie · JPEG la publicare, între 4:5 și 1,91:1.")}
                </div>
              )}
              <div className="row wrap between">
                <Button
                  disabled={busy}
                  variant="outline"
                  onClick={() => finish("save")}
                >
                  <Save />
                  {scheduled ? "Salvează modificările" : "Salvează draft"}
                </Button>
                <div className="row wrap">
                  <Button
                    disabled={!able || busy}
                    variant="outline"
                    onClick={() => open("publish")}
                  >
                    <Send />
                    Publică acum
                  </Button>
                  <Button
                    disabled={!able || busy}
                    onClick={() => open("schedule")}
                  >
                    <CalendarClock />
                    {scheduled ? "Reprogramează" : "Programează"}
                  </Button>
                </div>
              </div>
              {!selected?.active && (
                <small>
                  Poți salva draftul acum. Pentru publicare și programare,{" "}
                  {accounts.some(
                    (a) =>
                      a.active && (!instagram || a.provider === "instagram"),
                  ) ? (
                    "alege pagina sau profilul din lista de sus"
                  ) : (
                    <a className="link" href="#/accounts">
                      {instagram
                        ? "conectează Instagram"
                        : "conectează o pagină sau un profil"}
                    </a>
                  )}
                  .
                </small>
              )}
              {scheduled && (
                <small>
                  Modificările unei postări programate se aplică doar după
                  salvare.
                </small>
              )}
            </>
          )}
          {post && (
            <div className="row">
              <button className="link" onClick={() => open("history")}>
                Istoric publicare
              </button>
              {post.url && (
                <a
                  href={post.url}
                  className="link"
                  target="_blank"
                  rel="noreferrer"
                >
                  Vezi pe {network}
                </a>
              )}
            </div>
          )}
        </div>
        <section className="preview">
          <div className="row between">
            <h3>Previzualizare {network}</h3>
            <div className="tabs">
              <Icon
                title="Desktop"
                className={!mobile ? "chosen" : ""}
                onClick={() => device(false)}
              >
                <Monitor />
              </Icon>
              <Icon
                title="Mobil"
                className={mobile ? "chosen" : ""}
                onClick={() => device(true)}
              >
                <Smartphone />
              </Icon>
            </div>
          </div>
          <div className={"card sample " + (mobile ? "mobile" : "")}>
            {instagram ? (
              <InstagramPreview account={selected} media={media} body={body} />
            ) : (
              <>
                <div className="row padded">
                  <Avatar account={selected} name="LinkedIn" />
                  <div className="grow">
                    <strong>{selected?.name || "Pagină sau profil"}</strong>
                    <small className="row">
                      {selected &&
                        (selected.org
                          ? "Pagină de companie · "
                          : "Profil personal · ")}
                      Acum · <Globe2 size={12} />
                    </small>
                  </div>
                  <In />
                </div>
                <div className="posttext">
                  {body || (
                    <span className="muted">
                      Textul postării va apărea aici.
                    </span>
                  )}
                </div>
                <Gallery media={media} />
                <div className="sample-actions row between">
                  {[<ThumbsUp />, <MessageSquare />, <Repeat2 />, <Send />].map(
                    (x, i) => (
                      <span className="row" key={i}>
                        {x}
                        <i>
                          {
                            [
                              "Apreciază",
                              "Comentează",
                              "Repostează",
                              "Trimite",
                            ][i]
                          }
                        </i>
                      </span>
                    ),
                  )}
                </div>
              </>
            )}
          </div>
        </section>
      </div>
      {modal === "link" && (
        <Modal title="Adaugă un link" close={() => open("")}>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault();
              insert(" " + link + " ");
              setLink("");
              open("");
            }}
          >
            <input
              required
              type="url"
              pattern="https?://.+"
              value={link}
              placeholder="https://"
              onChange={(e) => setLink(e.target.value)}
            />
            <Button type="submit">Inserează în text</Button>
          </form>
        </Modal>
      )}
      {modal === "history" && post && (
        <History id={post.id} close={() => open("")} />
      )}
      {["publish", "schedule"].includes(modal) && (
        <Modal
          title={
            modal === "publish"
              ? "Publici acum pe " + network + "?"
              : "Programează pe " + network
          }
          close={() => open("")}
        >
          <p>
            Postarea va fi publică pe{" "}
            {instagram
              ? "contul Instagram"
              : selected?.org
                ? "pagina de companie"
                : "profilul personal"}{" "}
            <b>{selected?.name}</b>.
          </p>
          {modal === "schedule" && (
            <label>
              Data și ora · {me.timezone}
              <input
                type="datetime-local"
                value={time}
                onChange={(e) => when(e.target.value)}
              />
            </label>
          )}
          <Button disabled={busy || !able} onClick={() => finish(modal)}>
            <Check />
            {modal === "publish" ? "Confirm publicarea" : "Confirm programarea"}
          </Button>
        </Modal>
      )}
    </>
  );
}
