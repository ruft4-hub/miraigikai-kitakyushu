import type { Metadata } from "next";
import {
  LegalList,
  LegalPageLayout,
  LegalParagraph,
  LegalSectionTitle,
} from "@/components/layouts/legal-page-layout";

export const metadata: Metadata = {
  title: "利用規約 | みらい議会＠北九州市",
  description: "みらい議会＠北九州市の利用規約",
};

export default function TermsPage() {
  return (
    <LegalPageLayout
      title="利用規約"
      enLabel="Terms of Service"
      description="本サイトをご利用いただく際の基本的なルールです。"
      className="pt-24 md:pt-12"
    >
      <LegalParagraph>最終更新日：2026年12月7日</LegalParagraph>

      <section className="space-y-4">
        <LegalSectionTitle>第1条（本サイトについて）</LegalSectionTitle>
        <LegalParagraph>
          本サイトは、北九州市議会の公開資料を基に議案や審議に関する情報を提供する、個人による自主制作サイトです。北九州市、北九州市議会および政党チームみらいが運営する公式サイトではありません。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>第2条（掲載情報について）</LegalSectionTitle>
        <LegalParagraph>
          掲載する解説にはAIを活用しています。情報の正確性、完全性、最新性の確保に努めますが、誤りや更新の遅れが生じる場合があります。正確な内容は北九州市議会の公式資料をご確認ください。
        </LegalParagraph>
        <LegalParagraph>
          本サイトは特定の判断を求めるものではなく、利用者が自ら考え、判断するための情報を提供します。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>第3条（禁止事項）</LegalSectionTitle>
        <LegalList
          items={[
            "法令に違反する行為",
            "第三者の権利やプライバシーを侵害する行為",
            "不正アクセスや過剰な負荷による運営妨害",
            "運営者や公的機関になりすます行為",
            "誤り報告機能等を悪用する行為",
          ]}
        />
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>第4条（著作権・ライセンス）</LegalSectionTitle>
        <LegalParagraph>
          本サイトは、オープンソースソフトウェア「みらい議会」を改修して運営しています。対象となるソフトウェアにはGNU
          AGPL v3が適用されます。
        </LegalParagraph>
        <LegalParagraph>
          <a
            href="https://github.com/ruft4-hub/miraigikai-kitakyushu"
            target="_blank"
            rel="noopener noreferrer"
            className="underline"
          >
            ソースコード・ライセンス（GitHub）
          </a>
        </LegalParagraph>
        <LegalParagraph>
          引用する公式資料や第三者の著作物については、それぞれの権利者および利用条件に従ってください。本規約は、適用されるOSSライセンスに基づく権利を制限するものではありません。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>第5条（免責事項）</LegalSectionTitle>
        <LegalParagraph>
          本サイトの情報の利用により生じた損害について、運営者は法令上責任を負う場合を除き、責任を負いません。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>第6条（変更・停止）</LegalSectionTitle>
        <LegalParagraph>
          運営上の都合により、掲載内容や機能の変更、サービスの一時停止または終了を行う場合があります。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>第7条（規約の変更）</LegalSectionTitle>
        <LegalParagraph>
          本規約は必要に応じて見直し、変更後の内容を本サイトに掲載します。
        </LegalParagraph>
      </section>
    </LegalPageLayout>
  );
}
