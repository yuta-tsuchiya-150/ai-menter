<?php
declare(strict_types=1);

/**
 * Custom Tour Request Form - Configuration
 *
 * 管理者メールアドレス・割引コード（合言葉）・決済用URLは、以下のいずれかで変更できます：
 *  1. 同じフォルダに `.env` ファイルを配置する（推奨・Git管理外）
 *  2. 下記配列のデフォルト値を直接編集する
 */

if (!function_exists('ctr_load_env')) {
    /**
     * Load simple KEY=VALUE pairs from .env file if present.
     *
     * @param string $envPath
     * @return array<string, string>
     */
    function ctr_load_env(string $envPath): array
    {
        $values = [];
        if (!is_file($envPath) || !is_readable($envPath)) {
            return $values;
        }

        $lines = file($envPath, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
        if ($lines === false) {
            return $values;
        }

        foreach ($lines as $idx => $line) {
            if ($idx === 0) {
                // Strip UTF-8 BOM if saved by Windows/web editors
                $line = preg_replace('/^\xEF\xBB\xBF/', '', $line) ?? $line;
            }
            $trimmed = trim($line);
            if ($trimmed === '' || substr($trimmed, 0, 1) === '#') {
                continue;
            }
            $pos = strpos($trimmed, '=');
            if ($pos === false) {
                continue;
            }
            $key = trim(substr($trimmed, 0, $pos));
            $val = trim(substr($trimmed, $pos + 1));

            // Strip matching surrounding quotes
            if (
                strlen($val) >= 2 &&
                (($val[0] === '"' && $val[strlen($val) - 1] === '"') ||
                 ($val[0] === "'" && $val[strlen($val) - 1] === "'"))
            ) {
                $val = substr($val, 1, -1);
            }
            if ($key !== '') {
                $values[$key] = $val;
            }
        }
        return $values;
    }
}

$envValues = ctr_load_env(__DIR__ . '/.env');

$getSetting = static function (string $key, string $default) use ($envValues): string {
    if (isset($envValues[$key]) && $envValues[$key] !== '') {
        return $envValues[$key];
    }
    $sysVal = getenv($key);
    if ($sysVal !== false && $sysVal !== '') {
        return $sysVal;
    }
    return $default;
};

// 割引コード（合言葉）リストをカンマ区切りから正規化（大文字・空白除去）
$rawCodes      = $getSetting('DISCOUNT_CODES', 'SHIBUYA5');
$discountCodes = [];
foreach (explode(',', $rawCodes) as $codeItem) {
    $normalized = strtoupper(trim($codeItem));
    if ($normalized !== '') {
        $discountCodes[] = $normalized;
    }
}

return [
    // 管理者通知先メールアドレス（後で .env またはここで差し替え可能）
    'admin_email'       => $getSetting('ADMIN_EMAIL', 't1738315@gmail.com'),

    // 送信元メールアドレス（ConoHa WINGのドメインに合わせるとスパム判定されにくい）
    'mail_from_address' => $getSetting('MAIL_FROM_ADDRESS', 'noreply@2026091711175w334chu.conohawing.com'),
    'mail_from_name'    => $getSetting('MAIL_FROM_NAME', 'Japan Custom Tour Concierge'),

    // 自動返信メールに対する返信先
    'mail_reply_to'     => $getSetting('MAIL_REPLY_TO', 't1738315@gmail.com'),

    // 任意: ConoHa WING 認証付き SMTP 設定（設定すると PHP mail() より高い到達率で送信）
    'env_loaded'        => !empty($envValues),
    'smtp_host'         => $getSetting('SMTP_HOST', ''),
    'smtp_port'         => (int)$getSetting('SMTP_PORT', '465'),
    'smtp_user'         => $getSetting('SMTP_USER', ''),
    'smtp_password'     => $getSetting('SMTP_PASSWORD', ''),

    // ブランド名
    'brand_name'        => $getSetting('BRAND_NAME', 'Japan Inbound Tour Guides'),

    // タイムゾーン
    'timezone'          => $getSetting('APP_TIMEZONE', 'Asia/Tokyo'),

    // 料金体系 (USD)
    // 2日間工程: 通常 $35 / 割引コード適用時 $30、以降1日追加ごとに +$15
    'hook_tour_price_usd'  => (int)$getSetting('HOOK_TOUR_PRICE_USD', '5'),
    'base_days'            => (int)$getSetting('BASE_DAYS', '2'),
    'standard_price_usd'   => (int)$getSetting('STANDARD_PRICE_USD', '35'),
    'discounted_price_usd' => (int)$getSetting('DISCOUNTED_PRICE_USD', '30'),
    'extra_day_price_usd'  => (int)$getSetting('EXTRA_DAY_PRICE_USD', '15'),

    // フックツアー購入者向けの割引コード（合言葉・複数指定はカンマ区切り、大文字小文字不問）
    'discount_codes'    => $discountCodes,

    // 決済用URL（Stripe Payment Link 等を設定すると、受領メール・管理者返信テンプレに自動記載されます）
    // 空のままの場合は「販売側で内容確認後に決済用URLをメール送付」の文面で案内されます
    'payment_url_standard'   => $getSetting('PAYMENT_URL_STANDARD', ''),
    'payment_url_discounted' => $getSetting('PAYMENT_URL_DISCOUNTED', ''),

    // Google スプレッドシート連携（GAS ウェブアプリ Webhook・.env で管理）
    'gas_webhook_url'        => $getSetting('GAS_WEBHOOK_URL', ''),
    'gas_secret_token'       => $getSetting('GAS_SECRET_TOKEN', ''),

    // AIエージェント統制ダッシュボード連携（ConoHa VPS / https://ojuken-navi.com/agents/）
    // 無効化する場合は .env で DASHBOARD_WEBHOOK_URL=off を指定
    'dashboard_webhook_url'   => $getSetting('DASHBOARD_WEBHOOK_URL', 'https://ojuken-navi.com/agents/api/tour-requests/ingest'),
    'dashboard_webhook_token' => $getSetting('DASHBOARD_WEBHOOK_TOKEN', ''),

    // 受付ログ保存ディレクトリ（.htaccessで外部アクセス禁止）
    'data_dir'          => __DIR__ . '/data',

    // 連続送信抑止の最小間隔（秒）
    'rate_limit_seconds' => 30,

    // PDF言語の選択肢（ホワイトリスト）
    'language_options'  => [
        'English'                       => 'English',
        'Traditional Chinese'           => '繁體中文 (Traditional Chinese)',
        'Simplified Chinese'            => '简体中文 (Simplified Chinese)',
        'Korean'                        => '한국어 (Korean)',
        'Spanish'                       => 'Español (Spanish)',
        'French'                        => 'Français (French)',
        'Japanese'                      => 'Japanese (日本語)',
        'Other'                         => 'Other (please specify)',
    ],
];
