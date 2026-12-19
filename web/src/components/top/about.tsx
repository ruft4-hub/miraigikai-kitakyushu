import { EXTERNAL_LINKS } from "@/config/external-links";

export function About() {
  return (
    <section id="about" className="space-y-5 py-9 leading-relaxed">
      <h2 className="text-2xl font-bold text-primary-accent">
        このサイトについて
      </h2>
      <h3 className="text-xl font-bold">みらい議会＠北九州市とは</h3>
      <p className="text-lg font-bold">
        北九州市議会を、もっと身近に、もっとわかりやすく。
      </p>
      <p>
        みらい議会＠北九州市は、北九州市議会に提出された議案や議決結果を、市民の皆さまにわかりやすく伝えるサイトです。
      </p>
      <p>
        議案の内容や背景をわかりやすく伝え、市民一人ひとりが自分自身で考え、判断するきっかけを提供することを目指しています。
      </p>
      <p>
        チームみらいが開発したオープンソースソフトウェア「みらい議会」を活用しています。
      </p>
      <div className="flex flex-col items-start gap-3 text-sm font-bold text-primary-accent underline underline-offset-4">
        <a href={EXTERNAL_LINKS.TEAM_MIRAI_ABOUT}>「チームみらい」について ↗</a>
        <a href="https://gikai.team-mir.ai/">
          本家「みらい議会」（国会版）を見に行く ↗
        </a>
      </div>
      <div className="space-y-3 rounded-xl border border-amber-200 bg-white p-4 text-sm">
        <p>
          個人が自主的に開発・運営する非公式サイトです。チームみらい、北九州市および北九州市議会の公式サイトではありません。
        </p>
        <p>
          <strong>運営者</strong>　ルフト（みらい議会＠北九州市 運営者）
        </p>
        <a
          href={EXTERNAL_LINKS.REPORT}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-block font-bold text-primary-accent underline"
        >
          運営者に問い合わせる（Googleフォーム）↗
        </a>
      </div>
    </section>
  );
}
