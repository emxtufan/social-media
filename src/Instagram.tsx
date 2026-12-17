import { useState } from "react";
import {
  Bookmark,
  ChevronLeft,
  ChevronRight,
  Copy,
  Heart,
  Instagram,
  MessageCircle,
  Send,
  ImagePlus,
} from "lucide-react";
import { Avatar, Button, Icon, Ig, Modal } from "./components/ui";
import { me, nav, toast, type Media, type Account } from "./lib";

export function InstagramSetup({ close }: { close: () => void }) {
  const callback = me.instagram_callback;
  const fields = callback
    ? [
        ["OAuth redirect URI", callback],
        [
          "Deauthorize callback URL",
          callback.replace(/callback$/, "deauthorize"),
        ],
        ["Data deletion request URL", callback.replace(/callback$/, "delete")],
      ]
    : [];
  return (
    <Modal title="Conectează Instagram" close={close}>
      <div className="row">
        <Ig />
        <b>Cont Business sau Creator</b>
      </div>
      <div className="hint">
        {me.instagram === undefined
          ? "Repornește serverul cu Porneste.cmd și reîncarcă pagina pentru a activa integrarea Instagram."
          : me.instagram_notice ||
            "Verifică permisiunile din Meta și adresa de revenire."}
      </div>
      <p>
        În{" "}
        <a
          className="link"
          href="https://developers.facebook.com/apps/"
          target="_blank"
          rel="noreferrer"
        >
          Meta for Developers ↗
        </a>
        , alege <b>Instagram → API setup with Instagram login</b>. Adaugă contul
        profesional și acordă permisiunile de bază și de publicare.
      </p>
      <p>
        Meta trebuie să poată accesa prin HTTPS adresa de revenire și fișierele
        postării. ESA oferă linkuri temporare numai în timpul trimiterii.
      </p>
      {me.local_setup !== false && (
        <p>
          Deschide <b>Configureaza-Instagram.cmd</b> din Linktine. Introdu
          domeniul public, Instagram App ID și Instagram App Secret în consola
          locală. Repornește ESA. Găsești pașii în <b>INSTAGRAM_SETUP.md</b>.
        </p>
      )}
      {callback ? (
        fields.map(([label, value]) => (
          <div key={label}>
            <b>{label}</b>
            <div className="row">
              <code className="grow break-all">{value}</code>
              <Icon
                title={"Copiază " + label}
                onClick={async () => {
                  try {
                    await navigator.clipboard.writeText(value);
                    toast("Adresă copiată");
                  } catch {
                    toast("Selectează și copiază adresa afișată.", true);
                  }
                }}
              >
                <Copy />
              </Icon>
            </div>
          </div>
        ))
      ) : (
        <small>
          Adresa exactă pentru Meta va apărea după configurarea domeniului HTTPS
          public.
        </small>
      )}
      {me.instagram !== undefined && (
        <Button
          variant="outline"
          onClick={() => {
            close();
            nav("editor?platform=instagram");
          }}
        >
          Pregătește un draft Instagram
        </Button>
      )}
    </Modal>
  );
}

export function PlatformField() {
  return (
    <label>
      Rețea
      <select name="platform" defaultValue="linkedin">
        <option value="linkedin">LinkedIn</option>
        {me.instagram !== undefined && (
          <option value="instagram">Instagram</option>
        )}
      </select>
    </label>
  );
}

export function InstagramPreview({
  account,
  media,
  body,
}: {
  account?: Account;
  media: Media[];
  body: string;
}) {
  const [page, go] = useState(0);
  const index = Math.max(0, Math.min(page, media.length - 1)),
    item = media[index];
  const username = account?.name || "Cont Instagram";
  return (
    <>
      <div className="row padded">
        <Avatar account={account} name="Instagram" />
        <div className="grow">
          <strong>{username}</strong>
          <small className="block">
            {item?.kind === "video"
              ? "Reel"
              : media.length > 1
                ? "Carusel"
                : "Fotografie"}
          </small>
        </div>
        <Instagram size={22} />
      </div>
      <div className="ig-frame">
        {item?.kind === "video" ? (
          <video controls playsInline src={item.url} />
        ) : item?.kind === "image" ? (
          <img src={item.url} alt={item.name} />
        ) : (
          <div className="ig-empty">
            <ImagePlus size={32} />
            Adaugă o fotografie sau un Reel
          </div>
        )}
        {media.length > 1 && (
          <>
            <span className="ig-count">
              {index + 1} / {media.length}
            </span>
            {index > 0 && (
              <Icon
                title="Imaginea anterioară"
                className="ig-prev"
                onClick={() => go(index - 1)}
              >
                <ChevronLeft />
              </Icon>
            )}
            {index < media.length - 1 && (
              <Icon
                title="Imaginea următoare"
                className="ig-next"
                onClick={() => go(index + 1)}
              >
                <ChevronRight />
              </Icon>
            )}
          </>
        )}
      </div>
      <div className="row ig-actions" aria-hidden="true">
        <Heart />
        <MessageCircle />
        <Send />
        <span className="grow" />
        <Bookmark />
      </div>
      <div className="posttext">
        {account && <strong>{username} </strong>}
        {body || <span className="muted">Descrierea va apărea aici.</span>}
      </div>
    </>
  );
}
