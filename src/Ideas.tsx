import { useState } from "react";
import { BookOpen, Plus } from "lucide-react";
import { Button, Modal } from "./components/ui";
import { api, action, nav, refresh, type Post } from "./lib";

const ideas = [
  `Dacă aceeași comandă este tastată de trei ori, unde apare prima greșeală?

Un client trimite comanda pe email. Un coleg o copiază în Excel, altul o introduce în programul de gestiune, iar la final cineva verifică dacă prețurile coincid.

Înainte să alegi o soluție software, urmărește o singură comandă, de la email până la factură. La fiecare pas, notează ce informații se copiază și ce decizii ia omul.

Codul produsului și cantitatea pot fi preluate automat. O reducere neobișnuită sau o adresă incompletă merită trimisă unui coleg pentru verificare.

Aș începe cu o întrebare simplă pentru echipă. Ce informație ați introdus astăzi de mai multe ori?`,
  `Cum testezi o automatizare înainte să îi încredințezi facturile firmei?

Pune pe masă trei exemple. O factură obișnuită, una primită de două ori și una cu o sumă diferită de cea din comandă.

Pentru prima, verifică dacă datele ajung în câmpurile corecte. Pentru a doua, urmărește dacă sistemul recunoaște duplicatul. Pentru ultima, vezi dacă persoana care aprobă plata primește o explicație clară despre diferență.

Rulează testul pe copii, cu date fictive, și compară rezultatele cu ce ar fi făcut un coleg experimentat.

Ce excepție întâlnești suficient de des încât ai include-o în primul test?`,
  `Un raport de luni dimineață poate începe cu o singură întrebare. Ce decizie trebuie să luăm până la prânz?

Să presupunem că vrem să știm ce comenzi riscă să întârzie. Avem nevoie de termenul promis, stadiul comenzii și persoana care poate rezolva blocajul.

Dacă aceste informații există deja în trei aplicații, primul pas este să găsim un identificator comun. De exemplu, numărul comenzii.

Abia apoi are sens să automatizăm raportul. Iar dacă o comandă lipsește dintr-o aplicație, raportul ar trebui să semnaleze lipsa, ca să o putem verifica.

Ce decizie ar trebui să vă ajute să luați următorul raport?`,
];
export function Ideas({ posts }: { posts: Post[] }) {
  const [show, open] = useState(false),
    [busy, wait] = useState(false);
  return (
    <>
      <Button variant="outline" onClick={() => open(true)}>
        <BookOpen />
        Idei ESA
      </Button>
      {show && (
        <Modal
          title="Idei pentru ESA Coder Solutions"
          close={() => open(false)}
        >
          {ideas.map((body, i) => (
            <details key={i} className="card padded">
              <summary className="cursor-pointer font-semibold">
                {body.split("\n")[0]}
              </summary>
              <p className="whitespace-pre-line my-4">
                {body.slice(body.indexOf("\n")).trim()}
              </p>
              <Button
                disabled={busy}
                onClick={async () => {
                  wait(true);
                  await action(async () => {
                    const p =
                      posts.find(
                        (p) => p.body === body && p.status === "DRAFT",
                      ) || (await api<Post>("/v1/posts", "POST", { body }));
                    await refresh();
                    open(false);
                    nav("editor/" + p.id);
                  });
                  wait(false);
                }}
              >
                <Plus />
                Deschide ca draft
              </Button>
            </details>
          ))}
        </Modal>
      )}
    </>
  );
}
