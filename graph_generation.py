from pathlib import Path
import shutil
import matplotlib

matplotlib.use("Agg")  # GUIなしのWSL環境用バックエンド
from matplotlib import font_manager
import matplotlib.pyplot as plt
import openpyxl
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.chart.text import RichText
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
from openpyxl.utils import column_index_from_string, get_column_letter
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas


# ==========================================
# ユーティリティ関数
# ==========================================
def configure_japanese_font() -> None:
  """matplotlibで日本語が文字化けしないように利用可能な日本語フォントを設定する"""
  candidate_fonts = [
      "Noto Sans CJK JP",
      "Noto Sans JP",
      "IPAexGothic",
      "IPAGothic",
      "TakaoPGothic",
      "VL PGothic",
      "Yu Gothic",
      "Meiryo",
  ]
  available = {f.name for f in font_manager.fontManager.ttflist}
  for font in candidate_fonts:
    if font in available:
      plt.rcParams["font.family"] = font
      break
  plt.rcParams["axes.unicode_minus"] = False


def parse_column(col_input: str) -> int:
  """列の指定（A, B... または 1, 2...）を列番号に変換する"""
  col_input = col_input.strip()
  if col_input.isdigit():
    return int(col_input)
  return column_index_from_string(col_input.upper())


def parse_row(row_input: str, default: int = 2) -> int:
  """行の指定を数値に変換する（空欄の場合はデフォルト値を返す）"""
  row_input = row_input.strip()
  if not row_input:
    return default
  if row_input.isdigit() and int(row_input) >= 1:
    return int(row_input)
  raise ValueError(f"無効な行番号です: {row_input}")


def index_to_alpha(index: int) -> str:
  """0始まりの連番を a, b, ..., z, aa, ab... のアルファベットに変換する"""
  result = ""
  n = index
  while True:
    result = chr(ord("a") + (n % 26)) + result
    n = n // 26 - 1
    if n < 0:
      break
  return result


def create_tick_label_props(size_pt: int) -> RichText:
  """目盛り数値用の文字サイズ設定を作成する"""
  cp = CharacterProperties(sz=size_pt * 100)
  pp = ParagraphProperties(defRPr=cp)
  p = Paragraph(pPr=pp, endParaRPr=cp)
  return RichText(p=[p])


def set_axis_title_size(axis_title, size_pt: int) -> None:
  """軸ラベルの文字サイズを設定する"""
  cp = CharacterProperties(sz=size_pt * 100)
  for p in axis_title.tx.rich.p:
    p.pPr = ParagraphProperties(defRPr=cp)
    for r in p.r:
      r.rPr = cp


def extract_xy_data(
    ws, x_col: int, y_col: int, start_row: int
) -> tuple[list[float], list[float]]:
  """シートの指定列・開始行から数値データのペアを抽出する"""
  xs: list[float] = []
  ys: list[float] = []
  for row in range(start_row, ws.max_row + 1):
    x_val = ws.cell(row=row, column=x_col).value
    y_val = ws.cell(row=row, column=y_col).value
    if isinstance(x_val, (int, float)) and isinstance(y_val, (int, float)):
      xs.append(float(x_val))
      ys.append(float(y_val))
  return xs, ys


# ==========================================
# ステップ1: グラフ作成（outフォルダへ出力）
# ==========================================
def step1_create_charts(
    target_dir: Path,
    excel_files: list[Path],
    x_col: int,
    y_col: int,
    start_row: int,
    x_title: str,
    y_title: str,
    with_line: bool,
) -> Path:
  """元ファイルをoutフォルダにコピーし、全シートに散布図（点のみ or マーカー付き折れ線）を作成する"""
  print("\n--- [ステップ1] グラフ作成を開始します ---")
  out_dir = target_dir / "out"
  out_dir.mkdir(exist_ok=True)

  for file_path in excel_files:
    out_file_path = out_dir / file_path.name
    shutil.copy2(file_path, out_file_path)

    wb = openpyxl.load_workbook(out_file_path)

    for sheet_name in wb.sheetnames:
      ws = wb[sheet_name]
      max_row = ws.max_row

      if max_row < start_row:
        print(
            f"  スキップ: {file_path.name} [{sheet_name}]"
            f"（{start_row}行目以降にデータがありません）"
        )
        continue

      # 散布図の作成と黄金比（高さ13cm : 幅20.8cm）の設定
      chart = ScatterChart()
      chart.height = 13  # cm
      chart.width = 20.8  # cm (1 : 1.6)
      chart.legend = None

      # 軸の表示・目盛り数値・軸タイトルの外側配置設定
      chart.x_axis.delete = False
      chart.y_axis.delete = False
      chart.x_axis.tickLblPos = "low"
      chart.y_axis.tickLblPos = "low"
      chart.x_axis.majorTickMark = "none"
      chart.y_axis.majorTickMark = "none"

      # 目盛り数値の文字サイズ（14pt）
      chart.x_axis.txPr = create_tick_label_props(14)
      chart.y_axis.txPr = create_tick_label_props(14)

      # 軸ラベルの設定と文字サイズ（18pt）
      chart.x_axis.title = x_title
      chart.y_axis.title = y_title
      chart.x_axis.title.overlay = False
      chart.y_axis.title.overlay = False
      set_axis_title_size(chart.x_axis.title, 18)
      set_axis_title_size(chart.y_axis.title, 18)

      # データ範囲の指定（開始行から最終行まで）
      xvalues = Reference(ws, min_col=x_col, min_row=start_row, max_row=max_row)
      yvalues = Reference(ws, min_col=y_col, min_row=start_row, max_row=max_row)

      series = Series(yvalues, xvalues, title=y_title)

      # 線の設定（点のみ or マーカー付き折れ線）
      if with_line:
        series.graphicalProperties.line.solidFill = "1F4E78"
        series.graphicalProperties.line.width = 19050  # 1.5pt相当 (1pt = 12700 EMU)
        series.smooth = False  # 直線折れ線
      else:
        series.graphicalProperties.line.noFill = True

      # マーカー（点）のデザイン設定
      series.marker.symbol = "circle"
      series.marker.size = 7
      series.marker.graphicalProperties.solidFill = "1F4E78"
      series.marker.graphicalProperties.line.solidFill = "1F4E78"

      chart.series.append(series)

      # 縦軸の列（y_col）の +2列あけた開始行を基準に配置
      chart_pos = f"{get_column_letter(y_col + 2)}{start_row}"
      ws.add_chart(chart, chart_pos)

    wb.save(out_file_path)
    print(f"  完了: {out_file_path.name}")

  print("--- [ステップ1] グラフ作成が完了しました ---")
  return out_dir


# ==========================================
# ステップ2: グラフの画像保存（matplotlib直接描画）
# ==========================================
def step2_export_chart_images(
    target_dir: Path,
    out_dir: Path,
    x_col: int,
    y_col: int,
    start_row: int,
    x_title: str,
    y_title: str,
    with_line: bool,
) -> list[Path]:
  """outフォルダ内のExcelデータを読み取り、同じデザインのグラフをJPGとして保存する"""
  print("\n--- [ステップ2] グラフの画像保存を開始します ---")
  configure_japanese_font()

  out_files = sorted(
      f for f in out_dir.glob("*.xlsx") if not f.name.startswith("~$")
  )
  created_folders: list[Path] = []

  if not out_files:
    print("  エラー: outフォルダ内に処理対象のExcelファイルがありません。")
    return created_folders

  # 黄金比（幅20.8cm × 高さ13cm をインチ換算）
  fig_w_inch = 20.8 / 2.54
  fig_h_inch = 13.0 / 2.54

  for file_path in out_files:
    wb = openpyxl.load_workbook(file_path, data_only=True)
    img_folder = target_dir / file_path.stem
    img_folder.mkdir(exist_ok=True)
    created_folders.append(img_folder)

    chart_seq = 1
    for sheet_name in wb.sheetnames:
      ws = wb[sheet_name]
      if ws.max_row < start_row:
        continue

      xs, ys = extract_xy_data(
          ws, x_col=x_col, y_col=y_col, start_row=start_row
      )
      if not xs:
        continue

      fig, ax = plt.subplots(
          figsize=(fig_w_inch, fig_h_inch),
          dpi=200,
          edgecolor="#D9D9D9",
          linewidth=1.5,
      )

      # 点のみ or マーカー付き折れ線（色 #1F4E78）
      if with_line:
        ax.plot(
            xs,
            ys,
            color="#1F4E78",
            linewidth=1.8,
            marker="o",
            markersize=7,
            zorder=3,
        )
      else:
        ax.scatter(xs, ys, color="#1F4E78", s=48, marker="o", zorder=3)

      # 軸タイトル（18pt・太字）と目盛り数値（14pt）
      ax.set_xlabel(x_title, fontsize=18, fontweight="bold", labelpad=10)
      ax.set_ylabel(y_title, fontsize=18, fontweight="bold", labelpad=10)
      ax.tick_params(
          axis="both", which="major", labelsize=14, length=0, pad=8
      )

      # 縦横グリッド線（Excelと同等の濃さ・太さ）
      ax.grid(
          True,
          axis="both",
          linestyle="-",
          linewidth=0.7,
          color="#8C8C8C",
          zorder=0,
      )

      # 上下左右4辺の枠線をすべて表示（四角い枠）
      for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color("#595959")
        spine.set_linewidth(0.8)

      fig.tight_layout()

      img_name = f"{chart_seq:02d}_{sheet_name}.jpg"
      img_path = img_folder / img_name
      # グラフ全体（外周）にも薄いグレーの枠線を付ける場合は edgecolor と linewidth を指定
      fig.savefig(
          img_path,
          format="jpg",
          dpi=200,
          edgecolor=fig.get_edgecolor(),
          pil_kwargs={"quality": 95},
      )
      plt.close(fig)

      print(f"  保存: {img_folder.name}/{img_name}")
      chart_seq += 1

    wb.close()

  print("--- [ステップ2] グラフの画像保存が完了しました ---")
  return created_folders


# ==========================================
# ステップ3: PDF作成（3行2列グリッド・通しキャプション）
# ==========================================
def step3_create_pdfs(target_dir: Path) -> None:
  """target_dir内の各画像フォルダ（out以外）からoutput.pdfを作成する"""
  print("\n--- [ステップ3] PDF作成を開始します ---")

  # 日本語フォント（平成角ゴシック）を登録
  font_name = "HeiseiKakuGo-W5"
  pdfmetrics.registerFont(UnicodeCIDFont(font_name))

  # target_dir直下のサブフォルダから 'out' を除外して取得
  image_folders = sorted(
      d for d in target_dir.iterdir() if d.is_dir() and d.name != "out"
  )

  if not image_folders:
    print("  PDF作成対象の画像フォルダが見つかりませんでした。")
    return

  # A4縦サイズ設定（単位: pt）
  page_width, page_height = A4
  margin_x = 36
  margin_y = 36
  col_gap = 20
  row_gap = 28
  caption_height = 20

  cols = 2
  rows = 3
  per_page = cols * rows

  cell_width = (page_width - 2 * margin_x - col_gap) / cols
  cell_height = (page_height - 2 * margin_y - (rows - 1) * row_gap) / rows
  max_img_height = cell_height - caption_height

  for folder in image_folders:
    jpg_files = sorted(folder.glob("*.jpg"))
    if not jpg_files:
      continue

    pdf_path = folder / "output.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=A4)

    for idx, jpg_path in enumerate(jpg_files):
      # 6枚ごとに改ページ
      if idx > 0 and idx % per_page == 0:
        c.showPage()

      pos_in_page = idx % per_page
      r = pos_in_page // cols  # 0, 1, 2
      col = pos_in_page % cols  # 0, 1

      # セル左上の基準座標
      cell_x = margin_x + col * (cell_width + col_gap)
      cell_top_y = page_height - margin_y - r * (cell_height + row_gap)

      # アスペクト比を維持してセル内に収まる画像サイズを計算
      with Image.open(jpg_path) as im:
        orig_w, orig_h = im.size

      scale = min(cell_width / orig_w, max_img_height / orig_h)
      draw_w = orig_w * scale
      draw_h = orig_h * scale

      # セル内で水平中央・上寄せで描画
      img_x = cell_x + (cell_width - draw_w) / 2
      img_y = cell_top_y - draw_h
      c.drawImage(str(jpg_path), img_x, img_y, width=draw_w, height=draw_h)

      # ファイル名 "01_シート名" から先頭の "01_" を除去して純粋なシート名を取得
      stem = jpg_path.stem
      if "_" in stem and stem.split("_", 1)[0].isdigit():
        sheet_label = stem.split("_", 1)[1]
      else:
        sheet_label = stem

      alpha = index_to_alpha(idx)
      caption_text = f"{alpha}) {sheet_label}"

      # キャプションを画像の下に中央揃えで配置
      c.setFont(font_name, 10)
      caption_x = cell_x + cell_width / 2
      caption_y = img_y - 14
      c.drawCentredString(caption_x, caption_y, caption_text)

    c.save()
    print(f"  作成完了: {folder.name}/output.pdf（全{len(jpg_files)}枚）")

  print("--- [ステップ3] PDF作成が完了しました ---")


# ==========================================
# メイン処理
# ==========================================
def main():
  print("実行したい処理の範囲を選択してください:")
  print("  1: グラフ作成のみ（outフォルダにグラフ付きExcelを出力）")
  print("  2: グラフ作成 ＋ 画像保存（ファイル名ごとのフォルダにJPGを出力）")
  print("  3: グラフ作成 ＋ 画像保存 ＋ PDF作成（各フォルダにoutput.pdfを出力）")
  mode = input("入力（1 / 2 / 3）: ").strip()

  if mode not in {"1", "2", "3"}:
    print("エラー: 1, 2, 3 のいずれかを入力してください。")
    return

  print("\nグラフの種類を選択してください:")
  print("  1: 点のみ（散布図）")
  print("  2: マーカー付き折れ線（点 ＋ 線）")
  chart_type = input("入力（1 / 2）: ").strip()

  if chart_type not in {"1", "2"}:
    print("エラー: 1 または 2 を入力してください。")
    return
  with_line = chart_type == "2"

  # 対象フォルダの入力（Windowsのパス形式 C:\... が貼られても自動変換する配慮付き）
  folder_input = input(
      "\n対象の.xlsxファイルがあるフォルダのパスを入力してください: "
  ).strip()
  if len(folder_input) >= 2 and folder_input[1] == ":":
    drive = folder_input[0].lower()
    rest = folder_input[2:].replace("\\", "/")
    folder_input = f"/mnt/{drive}{rest}"

  target_dir = Path(folder_input).expanduser().resolve()

  if not target_dir.is_dir():
    print(f"エラー: フォルダが見つかりません ({target_dir})")
    return

  excel_files = sorted(
      f for f in target_dir.glob("*.xlsx") if not f.name.startswith("~$")
  )
  if not excel_files:
    print("指定されたフォルダ内に.xlsxファイルが見つかりませんでした。")
    return

  # グラフ設定の入力
  x_col = parse_column(
      input("横軸（X軸）にする列を入力してください（例: A または 1）: ")
  )
  y_col = parse_column(
      input("縦軸（Y軸）にする列を入力してください（例: B または 2）: ")
  )
  start_row = parse_row(
      input("データの開始行を入力してください（空欄の場合は 2 行目から）: "),
      default=2,
  )
  x_title = input("横軸（X軸）のタイトルを入力してください: ").strip()
  y_title = input("縦軸（Y軸）のタイトルを入力してください: ").strip()

  # ステップ1: グラフ作成
  out_dir = step1_create_charts(
      target_dir=target_dir,
      excel_files=excel_files,
      x_col=x_col,
      y_col=y_col,
      start_row=start_row,
      x_title=x_title,
      y_title=y_title,
      with_line=with_line,
  )

  # ステップ2: 画像保存
  if mode in {"2", "3"}:
    step2_export_chart_images(
        target_dir=target_dir,
        out_dir=out_dir,
        x_col=x_col,
        y_col=y_col,
        start_row=start_row,
        x_title=x_title,
        y_title=y_title,
        with_line=with_line,
    )

  # ステップ3: PDF作成
  if mode == "3":
    step3_create_pdfs(target_dir=target_dir)

  print("\nすべての処理が正常に完了しました！")


if __name__ == "__main__":
  main()
