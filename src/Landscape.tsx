// Original vector scenery. Fixed seed keeps the silhouette identical on refresh.
function forest(y: number, h: number, n: number) {
  let seed = 127;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  let path = "";
  for (let i = 0; i < n; i++) {
    const x = (i * 880) / n - 15,
      yy = y + 62 * Math.sin(x / 193) - 0.00055 * (x - 430) ** 2;
    const a = h * (0.12 + rnd() ** 2 * 0.9) * (1 + Math.abs(x - 360) / 490);
    const point = (dx: number, dy: number) =>
      (x + dx * a).toFixed(1) + " " + (yy - a + dy * a).toFixed(1);
    const points = [[0, 0]];
    for (let j = 1; j <= 7; j++) {
      points.push([0.026 * j, 0.138 * j], [0.014 * j, 0.138 * j - 0.045]);
    }
    points.push([0.012, 0.93], [0.012, 1.05]);
    path +=
      "M" +
      [...points, ...[...points].reverse().map(([x, y]) => [-x, y])]
        .map(([x, y]) => point(x, y))
        .join("L");
    path += "Z";
  }
  return path;
}
const trees = [forest(967, 61, 250), forest(1032, 127, 150)];
export function Landscape({ banner = false }: { banner?: boolean }) {
  return (
    <svg
      className="landscape"
      viewBox={banner ? "0 467 840 232" : "0 0 840 1080"}
      preserveAspectRatio={banner ? "xMaxYMid slice" : "xMidYMid slice"}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="sky" x2="0" y2="1">
          <stop stopColor="#7577e7" />
          <stop offset=".37" stopColor="#b5acfa" />
          <stop offset=".59" stopColor="#f9cbd4" />
          <stop offset=".72" stopColor="#ffdebd" />
        </linearGradient>
        <linearGradient id="haze" x2="0.15" y2="1">
          <stop stopColor="#7669cb" />
          <stop offset="1" stopColor="#c4b8ef" />
        </linearGradient>
        <linearGradient id="wing" x2="1" y2=".2">
          <stop stopColor="#f7f8ff" />
          <stop offset="1" stopColor="#fff" />
        </linearGradient>
        <radialGradient id="light">
          <stop stopColor="#fffbeb" />
          <stop offset="1" stopColor="#ffe7cc" stopOpacity="0" />
        </radialGradient>
        <filter id="grain">
          <feTurbulence
            type="fractalNoise"
            baseFrequency=".67"
            numOctaves="3"
            stitchTiles="stitch"
          />
        </filter>
        <path
          id="cloud"
          d="M0 0q25-4 38-5 12-17 42-7 34-41 82-2 48-15 80 7L360 0Z"
        />
      </defs>
      <rect width="840" height="1080" fill="url(#sky)" />
      <circle cx="466" cy="635" r="330" fill="url(#light)" opacity=".8" />
      <circle cx="466" cy="635" r="78" fill="#fff9dc" />
      <g fill="#fff" opacity=".39">
        <use href="#cloud" transform="translate(-69 477) scale(1.3 .85)" />
        <use href="#cloud" transform="translate(505 549) scale(1.55 .8)" />
        <use href="#cloud" transform="translate(84 598) scale(.74 .54)" />
        <use href="#cloud" transform="translate(660 361) scale(1.2 .9)" />
      </g>
      <g fill="#fff">
        {[
          [164, 315],
          [684, 221],
          [356, 340],
          [610, 444],
          [115, 547],
          [460, 279],
          [281, 455],
          [743, 493],
          [120, 146],
          [52, 397],
          [580, 90],
          [698, 305],
          [231, 240],
        ].map(([x, y], i) => (
          <path
            key={x}
            transform={
              "translate(" +
              x +
              " " +
              y +
              ") scale(" +
              (i % 3 === 0 ? 1 : 0.45) +
              ")"
            }
            d="M0-8Q0 0 6 0Q0 0 0 8Q0 0-6 0Q0 0 0-8"
          />
        ))}
      </g>
      <path
        transform={banner ? "translate(250 229) scale(.88 .78)" : undefined}
        d="M-50 610C135 597 311 488 268 430C219 364 135 528 351 465C378 457 397 439 418 416"
        fill="none"
        stroke="#fff"
        strokeWidth="2.8"
        strokeLinecap="round"
        strokeDasharray="9 12"
      />
      <g
        transform={
          banner
            ? "translate(570 497) scale(.54) rotate(5 130 90)"
            : "translate(330 300) rotate(5 130 90)"
        }
      >
        <path d="M0 79 272 0 87 121Z" fill="url(#wing)" />
        <path d="M87 121 272 0 115 148 89 193Z" fill="#7478da" />
        <path d="m89 193 28-62 55 18Z" fill="#5555b3" />
        <path d="M112 130 272 0 208 194Z" fill="#f3efff" />
        <path d="m112 130 96 64-74-76L272 0Z" fill="#e1ddff" />
      </g>
      <path
        d="M0 600 120 628 221 612 265 631 311 624 397 661 481 641 535 669 660 623 757 629 840 566V1080H0Z"
        fill="#d7abd6"
      />
      <path
        d="M0 564 73 592 132 654 183 649 242 681 289 717 373 693 410 709 528 666 668 700 840 610V1080H0Z"
        fill="#b09bdf"
      />
      <path
        d="M0 677 72 678 131 704 182 708 274 758 383 766 463 745 555 709 596 715 690 663 765 665 840 629V1080H0Z"
        fill="url(#haze)"
      />
      <path
        d="M0 680Q123 742 247 785T520 824Q709 777 840 696V1080H0Z"
        fill="#7b73ca"
      />
      <path
        d="M0 805 107 855 293 893Q430 854 549 828L710 766 840 710V1080H0Z"
        fill="#585ab4"
      />
      <path
        d="M0 766 109 795 250 880 348 899 499 961 840 830V1080H0Z"
        fill="#494b9f"
      />
      {[967, 1032].map((y, i) => (
        <g key={y} fill={i ? "#242764" : "#373982"}>
          <path d={trees[i]} />
          <path
            d={
              "M-5 1100 " +
              Array.from({ length: 87 }, (_, k) => {
                const x = k * 10 - 5;
                return (
                  "L" +
                  x +
                  " " +
                  (y + 62 * Math.sin(x / 193) - 0.00055 * (x - 430) ** 2 - 2)
                );
              }).join(" ") +
              "V1100Z"
            }
          />
        </g>
      ))}
      <rect
        width="100%"
        height="100%"
        opacity=".085"
        filter="url(#grain)"
        style={{ mixBlendMode: "multiply" }}
      />
    </svg>
  );
}
