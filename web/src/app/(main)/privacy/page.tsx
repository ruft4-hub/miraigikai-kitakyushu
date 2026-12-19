import type { Metadata } from "next";
import {
  LegalList,
  LegalPageLayout,
  LegalParagraph,
  LegalSectionTitle,
} from "@/components/layouts/legal-page-layout";
import { EXTERNAL_LINKS } from "@/config/external-links";

export const metadata: Metadata = {
  title: "プライバシーポリシー | みらい議会＠北九州市",
  description: "みらい議会＠北九州市における情報の取り扱い",
};

export default function PrivacyPage() {
  return (
    <LegalPageLayout
      title="プライバシーポリシー"
      enLabel="Privacy Policy"
      description="本サイトにおける情報の取り扱いについて説明します。"
      className="pt-24 md:pt-12"
    >
      <LegalParagraph>最終更新日：2026年12月7日</LegalParagraph>

      <section className="space-y-4">
        <LegalSectionTitle>1. 基本方針</LegalSectionTitle>
        <LegalParagraph>
          本サイトは個人による自主制作・運営サイトです。情報の取り扱いについては、必要最小限の取得と適切な管理に努めます。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>2. 取り扱う情報</LegalSectionTitle>
        <LegalList
          items={[
            "アクセスに伴うIPアドレスや通信・端末に関する情報",
            "議案の難易度やふりがななどの表示設定",
            "誤り報告機能を通じて利用者が送信した情報",
            "認証機能を利用した場合のセッション情報",
          ]}
        />
        <LegalParagraph>
          通常の議案閲覧に際して、氏名やメールアドレスの登録は求めません。誤り報告には個人情報や機密情報を入力しないでください。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>3. 利用目的</LegalSectionTitle>
        <LegalList
          items={[
            "サイトの提供および維持管理",
            "不正アクセスや過剰な利用の防止",
            "表示設定の保存",
            "掲載情報の訂正および改善",
          ]}
        />
        <LegalParagraph>
          取得した情報を広告配信や政党の政策立案に利用することはありません。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>4. Cookie・ブラウザ内保存</LegalSectionTitle>
        <LegalParagraph>
          本サイトでは、表示設定の保持などにCookieやブラウザ内の保存機能を使用します。利用者はブラウザの設定からこれらの情報を削除できます。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>5. 外部サービス</LegalSectionTitle>
        <LegalList
          items={[
            "Vercel：Webサイトの配信",
            "Supabase：データベースおよび認証基盤",
            "Rubyful：ふりがな表示機能",
          ]}
        />
        <LegalParagraph>
          外部サービスの利用に伴い、通信情報等が各サービス提供者により処理される場合があります。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>6. 安全管理・保管</LegalSectionTitle>
        <LegalParagraph>
          アクセス権限の制限や通信の暗号化などにより、情報の適切な管理に努めます。運営上の必要性や法令に応じて保管し、不要となった情報は適切に削除する方針です。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>7. 第三者への提供</LegalSectionTitle>
        <LegalParagraph>
          サイト運営に必要な委託、本人の同意がある場合、法令に基づく場合などを除き、個人情報を第三者に提供することはありません。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>8. お問い合わせ</LegalSectionTitle>
        <LegalParagraph>
          本サイトの掲載情報、運営および個人情報の取り扱いに関するお問い合わせは、以下のフォームからご連絡ください。
        </LegalParagraph>
        <LegalParagraph>
          <a
            href={EXTERNAL_LINKS.REPORT}
            target="_blank"
            rel="noopener noreferrer"
            className="underline"
          >
            お問い合わせ（Googleフォーム）↗
          </a>
        </LegalParagraph>
        <LegalParagraph>
          お問い合わせで取得した情報は、回答および必要な対応のために利用します。
        </LegalParagraph>
      </section>

      <section className="space-y-4">
        <LegalSectionTitle>9. 改訂</LegalSectionTitle>
        <LegalParagraph>
          本ポリシーは必要に応じて見直し、変更後の内容を本サイトに掲載します。
        </LegalParagraph>
      </section>
    </LegalPageLayout>
  );
}
