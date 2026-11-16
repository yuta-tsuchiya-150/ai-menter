#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
インバウンド向けツアー資料 PDF生成スクリプト (generate_pdf.py)

機能:
1. sample_data.json（または指定されたJSONデータ）を読み込み
2. Jinja2 を用いて template.html に変数を流し込み
3. Playwright (Chromium) を使用してピクセルパーフェクトなA4縦型印刷用PDFを出力
"""

import os
import sys
import json
import argparse
from pathlib import Path
from jinja2 import Environment, FileSystemLoader
from playwright.sync_api import sync_playwright


def generate_pdf(data_path="sample_data.json", template_path="template.html", output_path="output.pdf"):
    # カレントディレクトリまたはスクリプトのディレクトリを基準にする
    base_dir = Path(__file__).resolve().parent
    
    data_file = (base_dir / data_path) if not os.path.isabs(data_path) else Path(data_path)
    template_file = (base_dir / template_path) if not os.path.isabs(template_path) else Path(template_path)
    output_file = (base_dir / output_path) if not os.path.isabs(output_path) else Path(output_path)

    print(f"[1/4] Loading data from: {data_file.name}")
    if not data_file.exists():
        raise FileNotFoundError(f"Data file not found: {data_file}")
    
    with open(data_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    print(f"[2/4] Rendering template: {template_file.name}")
    env = Environment(loader=FileSystemLoader(str(template_file.parent)))
    template = env.get_template(template_file.name)
    rendered_html = template.render(**data)

    # レンダリング結果を一時HTMLファイルとして保存（相対パス画像を確実にロードさせるため）
    rendered_html_path = base_dir / "_rendered_temp.html"
    with open(rendered_html_path, "w", encoding="utf-8") as f:
        f.write(rendered_html)

    print(f"[3/4] Launching Playwright Chromium headless browser...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1240, "height": 1754}, # A4相当 (approx. 150 DPI)
            device_scale_factor=2 # 高解像度・Retina品質
        )
        page = context.new_page()

        # 一時HTMLファイルを読み込み（ネットワークアイドル待機）
        file_url = rendered_html_path.resolve().as_uri()
        print(f"      Navigating to: {file_url}")
        page.goto(file_url, wait_until="networkidle")

        # フォント読み込みの完了を待機
        page.evaluate("document.fonts.ready")

        print(f"[4/4] Generating A4 PDF to: {output_file}...")
        page.pdf(
            path=str(output_file),
            format="A4",
            print_background=True,
            margin={"top": "0mm", "bottom": "0mm", "left": "0mm", "right": "0mm"},
            prefer_css_page_size=True
        )

        browser.close()

    # 一時ファイルのクリーンアップ（デバッグ用に残したい場合はコメントアウト可）
    if rendered_html_path.exists():
        rendered_html_path.unlink()

    print(f"✅ Successfully generated PDF: {output_file} ({output_file.stat().st_size:,} bytes)")
    return str(output_file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate A4 Tour Guide PDF from HTML template and JSON data.")
    parser.add_argument("--data", default="sample_data.json", help="Path to JSON data file")
    parser.add_argument("--template", default="template.html", help="Path to Jinja2 HTML template")
    parser.add_argument("--output", default="output.pdf", help="Path to output PDF file")

    args = parser.parse_args()
    try:
        generate_pdf(args.data, args.template, args.output)
    except Exception as e:
        print(f"❌ Error generating PDF: {e}", file=sys.stderr)
        sys.exit(1)
