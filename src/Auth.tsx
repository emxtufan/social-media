import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  ArrowRight,
  Mail,
  LockKeyhole,
  Eye,
  EyeOff,
  UserRound,
  Building2,
  Sun,
  Moon,
} from "lucide-react";
import { Brand, Button, Icon } from "./components/ui";
import { api } from "./lib";
import { Landscape } from "./Landscape";
const rules = z.object({
  name: z.string().optional(),
  workspace: z.string().optional(),
  email: z.string().trim().email("Introdu o adresă de email validă."),
  password: z.string().min(10, "Folosește cel puțin 10 caractere.").max(256),
});
export function Theme() {
  const [dark, setDark] = useState(
    document.documentElement.classList.contains("dark"),
  );
  return (
    <Icon
      title={dark ? "Mod luminos" : "Mod întunecat"}
      onClick={() => {
        document.documentElement.classList.toggle("dark");
        setDark(!dark);
        localStorage.theme = dark ? "light" : "dark";
      }}
    >
      {dark ? <Sun /> : <Moon />}
    </Icon>
  );
}
export function Auth() {
  const [signup, set] = useState(!localStorage.known);
  const [visible, show] = useState(false);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
    setError,
    clearErrors,
  } = useForm<z.infer<typeof rules>>({ resolver: zodResolver(rules) });
  const submit = handleSubmit(async (data) => {
    try {
      await api("/auth/" + (signup ? "register" : "login"), "POST", data);
      localStorage.known = "1";
      location.replace("/#/dashboard");
      location.reload();
    } catch (e) {
      setError("root", { message: (e as Error).message });
    }
  });
  return (
    <main className="auth">
      <section className="access">
        <div className="row between">
          <Brand />
          <Theme />
        </div>
        <form onSubmit={submit} className="auth-form stack">
          <header>
            <h1>{signup ? "Creează un cont" : "Bine ai revenit"}</h1>
            <p>
              {signup
                ? "Configurează primul tău spațiu de lucru."
                : "Autentifică-te în spațiul tău de lucru."}
            </p>
          </header>
          {signup && (
            <>
              <label>
                Nume complet
                <div className="field">
                  <UserRound />
                  <input
                    required
                    autoComplete="name"
                    maxLength={80}
                    placeholder="Numele tău"
                    {...register("name")}
                  />
                </div>
              </label>
              <label>
                Spațiu de lucru
                <div className="field">
                  <Building2 />
                  <input
                    required
                    maxLength={80}
                    autoComplete="organization"
                    placeholder="Compania sau proiectul tău"
                    {...register("workspace")}
                  />
                </div>
              </label>
            </>
          )}
          <label>
            Adresă de email
            <div className="field">
              <Mail />
              <input
                autoComplete="email"
                placeholder="nume@companie.ro"
                type="email"
                required
                {...register("email")}
              />
            </div>
          </label>
          <label>
            Parolă
            <div className="field">
              <LockKeyhole />
              <input
                autoComplete={signup ? "new-password" : "current-password"}
                type={visible ? "text" : "password"}
                required
                placeholder={signup ? "Minimum 10 caractere" : "Parola ta"}
                {...register("password")}
              />
              <Icon
                title={visible ? "Ascunde parola" : "Arată parola"}
                onClick={() => show(!visible)}
              >
                {visible ? <EyeOff /> : <Eye />}
              </Icon>
            </div>
          </label>
          {(errors.root || errors.email || errors.password) && (
            <p className="error">
              {(errors.email || errors.password || errors.root)?.message}
            </p>
          )}
          <Button disabled={isSubmitting} type="submit">
            {isSubmitting
              ? "Se verifică…"
              : signup
                ? "Creează contul"
                : "Autentifică-te"}
            <ArrowRight />
          </Button>
          <p className="text-center">
            {signup ? "Ai deja cont?" : "Nu ai cont?"}{" "}
            <button
              className="link"
              type="button"
              onClick={() => {
                clearErrors();
                set(!signup);
              }}
            >
              {signup ? "Autentifică-te" : "Creează cont"}
            </button>
          </p>
        </form>
        <LegalLinks />
      </section>
      <div className="art">
        <Landscape />
        <h2>
          De la idee
          <br />
          la postare.
        </h2>
      </div>
    </main>
  );
}
const legal: Record<string, [string, string[]]> = {
  privacy: [
    "Politică de confidențialitate",
    [
      "ESA Coder Solutions operează ESA Social Manager. Platforma păstrează numele, emailul, parola sub formă de hash, apartenența la spații și acțiunile administrative.",
      "Pentru LinkedIn și Instagram păstrăm identificatorul, numele, fotografia disponibilă, permisiunile și autorizațiile criptate. Folosim datele pentru conectare, programare și publicare. Membrii spațiului pot vedea conținutul acestuia. În timpul publicării pe Instagram, Meta descarcă fișierele prin linkuri temporare semnate.",
      "Generatorul primește tema, numele spațiului și, pentru automatizări, începutul draftului precedent. Instanța locală folosește un model local. Administratorul poate configura alte servicii.",
      "Înainte de lansare trebuie completate datele operatorului, temeiurile de prelucrare, destinatarii, transferurile, termenele de păstrare și procedura de exercitare a drepturilor.",
    ],
  ],
  terms: [
    "Termeni și condiții",
    [
      "Conectează numai profiluri și pagini pe care ai dreptul să le gestionezi. Respectă drepturile asupra fișierelor și regulile rețelei.",
      "Controlează accesul echipei și cheile API. Verifică acuratețea textelor generate înainte de publicare. O programare confirmată autorizează trimiterea ulterioară. Serviciul depinde de disponibilitatea rețelei și de accesul acordat.",
      "Condițiile comerciale, răspunderea, identificarea operatorului și procedurile de încetare necesită revizuire.",
    ],
  ],
  deletion: [
    "Ștergerea datelor",
    [
      "Anulează programările, oprește automatizările, șterge drafturile și deconectează conturile. Ștergerea unui draft elimină textul din aplicație. Fișierele și istoricul pot rămâne pe server.",
      "Pentru ștergerea completă, solicită administratorului instanței eliminarea contului, fișierelor și datelor asociate, indicând emailul și spațiul vizat. Adresa de contact, verificarea identității, termenele și politica de backup trebuie definite înainte de lansare.",
      "Postările deja publicate se gestionează separat, direct pe LinkedIn sau Instagram.",
    ],
  ],
  disconnect: [
    "Deconectarea conturilor sociale",
    [
      "Un administrator deschide Conturi conectate, alege contul, apasă Deconectează și confirmă. Platforma elimină tokenurile și oprește programările viitoare ale contului. Verifică separat postările deja trimise sau în curs.",
      "Poți retrage și permisiunea din setările LinkedIn sau Instagram, în secțiunea aplicațiilor autorizate. Reconectarea necesită din nou autorizare.",
    ],
  ],
};
export function LegalLinks() {
  return (
    <footer>
      {Object.keys(legal).map((k, i) => (
        <a key={k} href={"#/" + k}>
          {
            [
              "Confidențialitate",
              "Termeni",
              "Ștergerea datelor",
              "Deconectare",
            ][i]
          }
        </a>
      ))}
    </footer>
  );
}
export function Legal({ page }: { page: string }) {
  const data = legal[page];
  return (
    <div className="legal stack">
      <Brand />
      <h1>{data[0]}</h1>
      <div className="hint">
        Proiect pentru verificare juridică înainte de lansarea publică.
      </div>
      {data[1].map((t) => (
        <p key={t}>{t}</p>
      ))}
      <a className="link" href="#/dashboard">
        Înapoi la aplicație
      </a>
      <LegalLinks />
    </div>
  );
}
export const isLegal = (path: string) => Object.hasOwn(legal, path);
