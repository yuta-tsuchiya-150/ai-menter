/* ==========================================================================
   ClearPath Official Corporate Website - Language Switcher & UI Interactions
   Default language: English (en) | One-click toggle to Japanese (ja)
   ========================================================================== */

(function () {
  "use strict";

  var STORAGE_KEY = "clearpath_lang";

  var translations = {
    en: {
      // Page metadata
      "meta.home.title": "ClearPath | Custom Japan Travel Guides, Digital Media & AI Solutions",
      "meta.home.desc": "ClearPath is a Tokyo-based studio creating bespoke Japan travel guide PDFs, specialized digital media platforms, and AI-powered web solutions.",
      "meta.privacy.title": "Privacy Policy | ClearPath",
      "meta.privacy.desc": "Privacy Policy and data handling standards of ClearPath (clearpathjp.com).",

      // Navigation
      "nav.about": "About",
      "nav.services": "Services",
      "nav.company": "Company",
      "nav.contact": "Contact",
      "nav.privacy": "Privacy Policy",
      "nav.home": "Home",

      // Hero
      "hero.badge": "Tokyo-Based Digital & Travel Studio",
      "hero.title.pre": "Clear Paths to Unforgettable ",
      "hero.title.accent": "Experiences & Insights.",
      "hero.subtitle": "In a world overflowing with fragmented information, ClearPath turns complexity into clarity—crafting bespoke Japan travel guides, curated information media, and practical AI-driven web solutions.",
      "hero.cta.services": "Our Services",
      "hero.cta.contact": "Contact Us",
      "hero.pillar.1": "Bespoke Japan Travel PDFs",
      "hero.pillar.2": "Curated Digital Media",
      "hero.pillar.3": "AI & Automation Tools",

      // About / Mission
      "about.eyebrow": "About & Mission",
      "about.title": "Organizing complexity into clear, actionable routes.",
      "about.lead": "Whether you are navigating Japan for the first time, researching specialized education or hobby fields, or streamlining operations with AI, ClearPath delivers reliable answers without the noise.",
      "mission.label": "Our Mission",
      "mission.heading": "Delivering the right route and trusted clarity to people around the world.",
      "mission.body": "Headquartered in Shibuya, Tokyo, ClearPath combines local Japanese expertise with modern AI technology. We bridge language and information gaps so travelers, readers, and teams can move forward with confidence.",
      "value.1.title": "Clarity Over Noise",
      "value.1.desc": "We distill overwhelming web information into structured, easy-to-follow guides and portals.",
      "value.2.title": "Local Depth & Accuracy",
      "value.2.desc": "Grounded in real on-the-ground Japanese insights—crowd-avoidance timing, local etiquette, and curated recommendations.",
      "value.3.title": "AI-Enhanced Craftsmanship",
      "value.3.desc": "We pair generative AI and automation with human editorial judgment for speed, precision, and warmth.",

      // Services
      "services.eyebrow": "Our Services",
      "services.title": "Three Pillars of ClearPath",
      "services.lead": "We operate across inbound travel publishing, niche digital media, and AI-enabled software tools.",

      "service.1.tag": "Inbound Travel",
      "service.1.title": "Custom Japan Travel Guides",
      "service.1.desc": "Tailor-made digital Japan travel guidebooks (PDF) created for international visitors—personalized to your travel dates, neighborhoods, group pace, and dietary needs.",
      "service.1.p1": "Fully customized itineraries & local insider tips",
      "service.1.p2": "Multilingual PDF delivery ready for offline mobile use",
      "service.1.p3": "Crowd-avoidance routes & dietary-friendly spot curation",
      "service.1.cta": "Inquire About Custom Guides",

      "service.2.tag": "Web Media",
      "service.2.title": "Digital Media & Information Platforms",
      "service.2.desc": "Planning and operation of specialized web portals and digital media that organize high-value, hard-to-find information across education, admissions, and hobby niches.",
      "service.2.p1": "Structured search portals for education & exam schedules",
      "service.2.p2": "Curated vertical media tailored to passionate communities",
      "service.2.p3": "Continuous automated updates for fresh, reliable data",
      "service.2.cta": "Partner With Our Media",

      "service.3.tag": "Technology",
      "service.3.title": "AI & Web Solutions",
      "service.3.desc": "Design and development of practical web tools and workflow automation solutions powered by generative AI—built to save time and unlock smarter decision-making.",
      "service.3.p1": "Generative AI workflow integration & automated reporting",
      "service.3.p2": "Lightweight web applications & data monitoring tools",
      "service.3.p3": "Operational efficiency solutions for small teams & creators",
      "service.3.cta": "Discuss a Project",

      // Company Overview
      "company.eyebrow": "Company Overview",
      "company.title": "Who We Are",
      "company.lead": "Key profile details for ClearPath.",
      "company.k.name": "Brand / Trade Name",
      "company.v.name": "ClearPath",
      "company.k.location": "Location",
      "company.v.location": "Shibuya-ku, Tokyo, Japan",
      "company.k.business": "Core Activities",
      "company.v.business": "Custom Japan Travel Guide Creation (Inbound) / Digital Media & Web Portal Operation / AI & Web Tool Development",
      "company.k.domain": "Official Website",
      "company.k.email": "Contact Email",

      // Contact
      "contact.eyebrow": "Contact",
      "contact.title": "Let’s Build Your Clear Path.",
      "contact.desc": "For custom Japan travel guide inquiries, media collaborations, or AI & web tool consultations, please reach out by email. We typically respond within 1–2 business days in English or Japanese.",
      "contact.btn.email": "Email tour@clearpathjp.com",
      "contact.btn.copy": "Copy Email Address",
      "contact.btn.copied": "Copied!",
      "contact.note": "Available in English & Japanese · Tokyo, Japan (JST / UTC+9)",

      // Footer
      "footer.copy": "© 2026 ClearPath. All rights reserved.",

      // Privacy Policy Page
      "privacy.eyebrow": "Legal & Trust",
      "privacy.title": "Privacy Policy",
      "privacy.updated": "Effective Date: December 23, 2026 · ClearPath (clearpathjp.com)",
      "privacy.s1.h": "1. Basic Policy",
      "privacy.s1.p": "ClearPath (located in Shibuya-ku, Tokyo, Japan) respects your privacy and handles personal information in compliance with Japan’s Act on the Protection of Personal Information (APPI) and applicable data protection principles.",
      "privacy.s2.h": "2. Information We Collect",
      "privacy.s2.p": "We may collect the following information when you contact us or use our services:",
      "privacy.s2.l1": "Contact information such as your name and email address.",
      "privacy.s2.l2": "Request details submitted for custom travel guides or project inquiries (e.g., travel dates, group composition, preferences, dietary restrictions).",
      "privacy.s2.l3": "Technical access logs (such as browser type, IP address, and access timestamps) needed for security and site improvement.",
      "privacy.s3.h": "3. Purpose of Use",
      "privacy.s3.p": "Collected information is used strictly for the following purposes:",
      "privacy.s3.l1": "Responding to inquiries, providing quotes, and communicating regarding requested services.",
      "privacy.s3.l2": "Creating and delivering custom digital travel guide PDFs and related materials.",
      "privacy.s3.l3": "Maintaining security, preventing spam/abuse, and improving our web services and media.",
      "privacy.s4.h": "4. Third-Party Disclosure",
      "privacy.s4.p": "We do not sell, rent, or provide your personal information to third parties without your consent, except where required by law or strictly necessary for payment processing or infrastructure operation under appropriate safeguards.",
      "privacy.s5.h": "5. Service Scope & Disclaimer",
      "privacy.s5.p": "ClearPath’s custom travel guide service provides digital informational materials only and does not act as a licensed travel booking agency. While we strive for accuracy across our guides and media, third-party hours, prices, and policies may change without notice.",
      "privacy.s6.h": "6. Data Security & Requests",
      "privacy.s6.p": "We implement appropriate technical and organizational measures to prevent unauthorized access, leakage, or loss of personal data. If you wish to request access, correction, or deletion of your personal data, please contact us at the email below.",
      "privacy.s7.h": "7. Contact Information",
      "privacy.s7.p": "ClearPath Privacy Desk (Shibuya-ku, Tokyo, Japan) — Email: ",
      "privacy.back": "← Back to ClearPath Home"
    },

    ja: {
      // Page metadata
      "meta.home.title": "ClearPath（クリアパス）| 訪日カスタム旅行ガイド・専門メディア・AIソリューション",
      "meta.home.desc": "ClearPath（クリアパス）は、訪日外国人向けオーダーメイド旅行ガイドPDF制作、専門情報メディア運営、AI・Webツール開発を手がける東京拠点のデジタルスタジオです。",
      "meta.privacy.title": "プライバシーポリシー | ClearPath（クリアパス）",
      "meta.privacy.desc": "ClearPath（clearpathjp.com）の個人情報保護方針・プライバシーポリシー。",

      // Navigation
      "nav.about": "理念・概要",
      "nav.services": "事業内容",
      "nav.company": "運営概要",
      "nav.contact": "お問い合わせ",
      "nav.privacy": "プライバシーポリシー",
      "nav.home": "トップへ",

      // Hero
      "hero.badge": "東京拠点のデジタル＆トラベルスタジオ",
      "hero.title.pre": "迷わない選択と、",
      "hero.title.accent": "確かな価値を届ける。",
      "hero.subtitle": "情報があふれる時代だからこそ、ClearPathは複雑な選択肢をシンプルに整理します。訪日カスタム旅行ガイド制作、専門情報メディア運営、AI・Webソリューションを通じて、世界中の人々へ最適なルートを届けます。",
      "hero.cta.services": "事業内容を見る",
      "hero.cta.contact": "お問い合わせ",
      "hero.pillar.1": "訪日カスタム旅行PDF制作",
      "hero.pillar.2": "専門情報メディア運営",
      "hero.pillar.3": "AI活用・Webツール開発",

      // About / Mission
      "about.eyebrow": "About & Mission",
      "about.title": "複雑な情報を整理し、迷わない最適な答えへ。",
      "about.lead": "初めての日本旅行の計画から、専門性の高い教育・ホビー分野の情報収集、生成AIによる業務効率化まで。ClearPathはノイズを取り除き、誰もが安心して一歩を踏み出せる道筋を設計します。",
      "mission.label": "Our Mission",
      "mission.heading": "世界中の人に、迷わず進める「明確な道（Clear Path）」を届ける。",
      "mission.body": "東京都渋谷区を拠点に、日本ならではの現地知見と最新のAI・Web技術を融合。言語や情報の壁を越え、旅行者・読者・ビジネスパートナーに確かな体験とインサイトを提供します。",
      "value.1.title": "ノイズを削ぎ落とす編集力",
      "value.1.desc": "散在する膨大なWeb情報を体系化し、直感的に使えるガイドやポータルへ再構成します。",
      "value.2.title": "一次情報と現地目線の深さ",
      "value.2.desc": "混雑回避の時間帯や食事制限への配慮など、現場に根ざした実用的な知見を重視します。",
      "value.3.title": "AIと人の目利きの融合",
      "value.3.desc": "生成AIと自動化技術でスピードと網羅性を高めつつ、人の編集視点で品質と温かみを担保します。",

      // Services
      "services.eyebrow": "Our Services",
      "services.title": "ClearPathの3つの事業",
      "services.lead": "インバウンド旅行ガイド制作、専門情報メディア、AI・Web開発の3領域を展開しています。",

      "service.1.tag": "インバウンド旅行",
      "service.1.title": "訪日カスタムツアー企画・ガイド制作",
      "service.1.desc": "訪日外国人観光客向けに、希望エリア・日程・グループ構成・食事制限に合わせた完全オーダーメイドの日本旅行ガイドブック（PDF）を多言語で制作・提供します。",
      "service.1.p1": "希望条件に沿った完全オーダーメイド行程＆ローカル裏ワザ",
      "service.1.p2": "スマホのオフライン閲覧・印刷に最適な多言語PDF納品",
      "service.1.p3": "混雑回避ルートやアレルギー・宗教食への丁寧な対応",
      "service.1.cta": "カスタムガイドについて相談する",

      "service.2.tag": "Webメディア",
      "service.2.title": "専門情報メディア・ポータル運営",
      "service.2.desc": "教育・受験情報やホビー分野など、ニッチでありながら意思決定に直結する価値の高い情報を分かりやすく整理・発信するWebポータルおよび情報メディアを運営しています。",
      "service.2.p1": "教育・受験イベント日程等を網羅する検索ポータル運営",
      "service.2.p2": "専門領域に特化した信頼性の高い解説・アーカイブ発信",
      "service.2.p3": "自動巡回・更新の仕組みによる鮮度の高い情報提供",
      "service.2.cta": "メディア掲載・提携のご相談",

      "service.3.tag": "テクノロジー",
      "service.3.title": "AI活用・Webツール開発",
      "service.3.desc": "生成AIや自動化技術を活用した実用的なWebツール・業務効率化ソリューションを企画・開発。日々の情報収集やコンテンツ制作、運用業務をスマートに加速します。",
      "service.3.p1": "生成AIを組み込んだ業務自動化・レポート生成基盤",
      "service.3.p2": "軽量なWebアプリケーション・情報監視ツールの開発",
      "service.3.p3": "スモールチーム・個人事業主向けの実践的DX支援",
      "service.3.cta": "開発・導入のご相談",

      // Company Overview
      "company.eyebrow": "Company Overview",
      "company.title": "運営概要",
      "company.lead": "ClearPath（クリアパス）の基本情報です。",
      "company.k.name": "屋号 / ブランド名",
      "company.v.name": "ClearPath（クリアパス）",
      "company.k.location": "所在地",
      "company.v.location": "東京都渋谷区（Tokyo, Japan）",
      "company.k.business": "事業内容",
      "company.v.business": "訪日カスタム旅行ガイド制作（インバウンド）／専門情報メディア・Webポータル運営／AI活用・Webツール企画開発",
      "company.k.domain": "公式ドメイン",
      "company.k.email": "連絡先メール",

      // Contact
      "contact.eyebrow": "Contact",
      "contact.title": "お問い合わせ",
      "contact.desc": "訪日カスタム旅行ガイドのご依頼、運営メディアへの掲載・提携、AI・Webツール開発のご相談は下記メールアドレスまでお気軽にご連絡ください。通常1〜2営業日以内にご返信いたします。",
      "contact.btn.email": "メールを送る（tour@clearpathjp.com）",
      "contact.btn.copy": "メールアドレスをコピー",
      "contact.btn.copied": "コピーしました！",
      "contact.note": "日本語・英語対応 · 東京拠点（平日 10:00〜18:00 JST）",

      // Footer
      "footer.copy": "© 2026 ClearPath. All rights reserved.",

      // Privacy Policy Page
      "privacy.eyebrow": "Legal & Trust",
      "privacy.title": "プライバシーポリシー（個人情報保護方針）",
      "privacy.updated": "制定日：2026年12月23日 · ClearPath（clearpathjp.com）",
      "privacy.s1.h": "1. 基本方針",
      "privacy.s1.p": "ClearPath（所在地：東京都渋谷区）は、ご利用者様の個人情報の重要性を認識し、個人情報の保護に関する法律（個人情報保護法）その他の関係法令を遵守のうえ、適切な管理と保護に努めます。",
      "privacy.s2.h": "2. 取得する情報",
      "privacy.s2.p": "お問い合わせや各サービスのご利用にあたり、以下の情報を取得する場合があります。",
      "privacy.s2.l1": "お名前・メールアドレス等のご連絡先情報",
      "privacy.s2.l2": "カスタム旅行ガイド制作や各種ご相談時に入力いただくご要望（旅行日程、人数構成、興味関心、食事制限等）",
      "privacy.s2.l3": "セキュリティ維持およびサービス改善のためのアクセスログ情報（IPアドレス、ブラウザ種別、アクセス日時等）",
      "privacy.s3.h": "3. 利用目的",
      "privacy.s3.p": "取得した個人情報は、以下の目的の範囲内でのみ利用いたします。",
      "privacy.s3.l1": "お問い合わせへの回答、お見積りの提示、および必要なご連絡のため",
      "privacy.s3.l2": "オーダーメイド旅行ガイドPDF等の制作および納品のため",
      "privacy.s3.l3": "不正アクセス・スパム防止およびWebサイト・メディアの品質向上のため",
      "privacy.s4.h": "4. 第三者提供の制限",
      "privacy.s4.p": "法令に基づく場合を除き、ご本人の同意なく個人情報を第三者へ販売・提供することはありません。決済処理やインフラ運用等で業務委託を行う場合は、適切な安全管理のもと最小限の範囲で取り扱います。",
      "privacy.s5.h": "5. サービス範囲および免責事項",
      "privacy.s5.p": "ClearPathのカスタム旅行ガイド制作はデジタル資料（情報提供）の作成サービスであり、航空券・宿泊・飲食店・チケット等の予約代行を行う旅行業ではありません。また、掲載情報の正確性には万全を期しておりますが、各施設の営業時間・料金等は予告なく変更される場合があります。",
      "privacy.s6.h": "6. 安全管理措置および開示・削除等のご請求",
      "privacy.s6.p": "個人情報の漏えい・滅失・毀損を防止するため、適切な技術的・組織的安全管理措置を講じます。ご本人からの開示・訂正・削除等のご希望には、本人確認のうえ速やかに対応いたします。",
      "privacy.s7.h": "7. お問い合わせ窓口",
      "privacy.s7.p": "ClearPath 個人情報お問い合わせ窓口（東京都渋谷区） メール：",
      "privacy.back": "← ClearPath トップページへ戻る"
    }
  };

  function getInitialLang() {
    var params = new URLSearchParams(window.location.search);
    var urlLang = params.get("lang");
    if (urlLang === "ja" || urlLang === "en") {
      return urlLang;
    }
    try {
      var saved = localStorage.getItem(STORAGE_KEY);
      if (saved === "ja" || saved === "en") {
        return saved;
      }
    } catch (e) {
      // Ignore storage access restrictions
    }
    return "en"; // Default to English for inbound visitors
  }

  function applyLanguage(lang) {
    var dict = translations[lang] || translations.en;
    document.documentElement.lang = lang;

    // Update page title & meta description
    var pageType = document.body.getAttribute("data-page") || "home";
    var titleKey = "meta." + pageType + ".title";
    var descKey = "meta." + pageType + ".desc";
    if (dict[titleKey]) {
      document.title = dict[titleKey];
    }
    var metaDesc = document.querySelector('meta[name="description"]');
    if (metaDesc && dict[descKey]) {
      metaDesc.setAttribute("content", dict[descKey]);
    }

    // Update all text elements
    var nodes = document.querySelectorAll("[data-i18n]");
    for (var i = 0; i < nodes.length; i++) {
      var key = nodes[i].getAttribute("data-i18n");
      if (Object.prototype.hasOwnProperty.call(dict, key)) {
        nodes[i].textContent = dict[key];
      }
    }

    // Update toggle buttons state
    var btns = document.querySelectorAll(".lang-btn");
    for (var j = 0; j < btns.length; j++) {
      var btnLang = btns[j].getAttribute("data-lang");
      var isActive = btnLang === lang;
      btns[j].classList.toggle("is-active", isActive);
      btns[j].setAttribute("aria-pressed", isActive ? "true" : "false");
    }

    try {
      localStorage.setItem(STORAGE_KEY, lang);
    } catch (e) {
      // Ignore storage errors
    }
  }

  function init() {
    var currentLang = getInitialLang();
    applyLanguage(currentLang);

    // Language switch buttons
    var langButtons = document.querySelectorAll(".lang-btn");
    for (var i = 0; i < langButtons.length; i++) {
      langButtons[i].addEventListener("click", function () {
        var nextLang = this.getAttribute("data-lang");
        if (nextLang === "en" || nextLang === "ja") {
          currentLang = nextLang;
          applyLanguage(currentLang);
        }
      });
    }

    // Mobile navigation drawer
    var menuToggle = document.getElementById("menuToggle");
    var mobileNav = document.getElementById("mobileNav");
    if (menuToggle && mobileNav) {
      menuToggle.addEventListener("click", function () {
        var isOpen = mobileNav.classList.toggle("is-open");
        menuToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
      });

      var mobileLinks = mobileNav.querySelectorAll("a");
      for (var k = 0; k < mobileLinks.length; k++) {
        mobileLinks[k].addEventListener("click", function () {
          mobileNav.classList.remove("is-open");
          menuToggle.setAttribute("aria-expanded", "false");
        });
      }
    }

    // Copy email helper button
    var copyBtn = document.getElementById("copyEmailBtn");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        var email = "tour@clearpathjp.com";
        var labelSpan = copyBtn.querySelector("[data-i18n]");
        var doneText = (translations[currentLang] && translations[currentLang]["contact.btn.copied"]) || "Copied!";
        var origText = (translations[currentLang] && translations[currentLang]["contact.btn.copy"]) || "Copy Email Address";

        var onCopied = function () {
          if (labelSpan) labelSpan.textContent = doneText;
          setTimeout(function () {
            if (labelSpan) labelSpan.textContent = origText;
          }, 2000);
        };

        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(email).then(onCopied).catch(function () {});
        } else {
          var tempInput = document.createElement("input");
          tempInput.value = email;
          document.body.appendChild(tempInput);
          tempInput.select();
          try {
            document.execCommand("copy");
            onCopied();
          } catch (e) {}
          document.body.removeChild(tempInput);
        }
      });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
