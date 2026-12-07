import type { Metadata } from "next";
import {
  LegalPageLayout,
  LegalParagraph,
  LegalSectionTitle,
} from "@/components/layouts/legal-page-layout";

export const metadata: Metadata = {
  title: "オープンデータAPI | みらい議会＠北九州市",
  description: "公開議案の情報を取得するためのAPIの案内です。",
};

export default function OpenDataApiPage() {
  return (
    <LegalPageLayout
      title="オープンデータAPI"
      enLabel="Open Data API"
      description="公開されている議案情報を取得できます。"
      className="pt-24 md:pt-12"
    >
      <section className="space-y-4">
        <LegalSectionTitle>議案一覧の取得</LegalSectionTitle>
        <LegalParagraph>
          GET /api/open-data/bills
        </LegalParagraph>
        <LegalParagraph>
          公開済みの議案情報をJSON形式で取得できます。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>議案詳細の取得</LegalSectionTitle>
        <LegalParagraph>
          GET /api/open-data/bills/（議案ID）
        </LegalParagraph>
        <LegalParagraph>
          公開済みの議案の詳細情報を取得できます。
          非公開の議案は取得できません。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>利用上の注意</LegalSectionTitle>
        <LegalParagraph>
          安定した運営のため、アクセス回数に制限があります。
          掲載情報の正確性や最新性については、
          北九州市議会の公式資料をご確認ください。
          現在、AIインタビュー機能は提供していません。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>ソースコード</LegalSectionTitle>
        <LegalParagraph>
          <a
            href="https://github.com/ruft4-hub/miraigikai-kitakyushu"
            target="_blank"
            rel="noopener noreferrer"
            className="underline"
          >
            GitHubで実装を確認する
          </a>
        </LegalParagraph>
      </section>
    </LegalPageLayout>
  );
}
