import { LinkButton } from "@/components/top/link-button";
import { EXTERNAL_LINKS } from "@/config/external-links";

export function BillDisclaimer() {
  return (
    <div className="space-y-6 pt-4 pb-10">
      {/* データの出典について */}
      <div className="space-y-3">
        <h3 className="text-sm font-bold text-black">掲載コンテンツについて</h3>
        <p className="text-xs leading-relaxed text-mirai-text-note">
          本サイトは、北九州市議会の公開資料を基に、議案や審議に関する情報を分かりやすく提供することを目的とした非公式サイトです。
        </p>
        <p className="text-xs leading-relaxed text-mirai-text-note">
          掲載する解説や要約は公式見解ではありません。議案の正確な内容や議決結果については、北九州市議会の公式資料をご確認ください。
        </p>
      </div>

      {/* 掲載コンテンツについての免責事項 */}
      <div className="space-y-3">
        <h3 className="text-sm font-bold text-black">免責事項</h3>
        <p className="text-xs leading-relaxed text-mirai-text-note">
          本サイトで公開する情報は、可能な限り正確かつ最新の情報を反映するよう努めていますが、その正確性・完全性・即時性について保証するものではありません。議案の解説作成にはAIを活用していますが、生成された内容には誤りが含まれる可能性があります。正確な情報は、公式文書や一次資料をご確認ください。
        </p>
      </div>

      <LinkButton
        href={EXTERNAL_LINKS.FAQ}
        icon={{
          src: "/icons/question-bubble.svg",
          alt: "note",
          width: 22,
          height: 22,
        }}
      >
        本家みらい議会のFAQ（外部サイト）
      </LinkButton>
    </div>
  );
}
