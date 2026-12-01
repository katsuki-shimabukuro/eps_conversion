from pathlib import Path
import openpyxl
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.chart.text import RichText
from openpyxl.drawing.text import CharacterProperties, Paragraph, ParagraphProperties
from openpyxl.utils import column_index_from_string, get_column_letter


def parse_column(col_input: str) -> int:
  """列の指定（A, B... または 1, 2...）を列番号に変換する"""
  col_input = col_input.strip()
  if col_input.isdigit():
    return int(col_input)
  return column_index_from_string(col_input.upper())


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


def main():
  # 1. 対象フォルダの入力
  folder_input = input(
      "対象の.xlsxファイルがあるフォルダのパスを入力してください: "
  ).strip()
  target_dir = Path(folder_input).expanduser().resolve()

  if not target_dir.is_dir():
    print(f"エラー: フォルダが見つかりません ({target_dir})")
    return

  # 2. フォルダ内の.xlsxファイルを取得（Excelの一時ファイル ~$ は除外）
  excel_files = sorted(
      f for f in target_dir.glob("*.xlsx") if not f.name.startswith("~$")
  )

  if not excel_files:
    print("指定されたフォルダ内に.xlsxファイルが見つかりませんでした。")
    return

  # 3. グラフにする列の指定（1番目: 横軸, 2番目: 縦軸）
  x_col_str = input("横軸（X軸）にする列を入力してください（例: A または 1）: ")
  y_col_str = input("縦軸（Y軸）にする列を入力してください（例: B または 2）: ")
  x_col = parse_column(x_col_str)
  y_col = parse_column(y_col_str)

  # 5. 横軸・縦軸のタイトル入力
  x_title = input("横軸（X軸）のタイトルを入力してください: ").strip()
  y_title = input("縦軸（Y軸）のタイトルを入力してください: ").strip()

  # 6. 全ファイル・全シートに対してグラフを作成
  for file_path in excel_files:
    wb = openpyxl.load_workbook(file_path)

    for sheet_name in wb.sheetnames:
      ws = wb[sheet_name]
      max_row = ws.max_row

      # データが2行目以降に存在しない場合はスキップ
      if max_row < 2:
        continue

      # 4. 散布図（点のみ）の作成と黄金比（高さ13cm : 幅20.8cm）の設定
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

      # データ範囲の指定（1行目はヘッダー、2行目から最終行まで）
      xvalues = Reference(ws, min_col=x_col, min_row=2, max_row=max_row)
      yvalues = Reference(ws, min_col=y_col, min_row=1, max_row=max_row)

      series = Series(yvalues, xvalues, title_from_data=True)
      # 線の非表示と点（マーカー）のデザイン設定
      series.graphicalProperties.line.noFill = True
      series.marker.symbol = "circle"
      series.marker.size = 7
      series.marker.graphicalProperties.solidFill = "1F4E78"
      series.marker.graphicalProperties.line.solidFill = "1F4E78"

      chart.series.append(series)

      # 縦軸の列（y_col）の +2列あけた1行目を基準に配置
      chart_pos = f"{get_column_letter(y_col + 2)}1"
      ws.add_chart(chart, chart_pos)

    wb.save(file_path)
    print(f"完了: {file_path.name}")

  print("すべての処理が完了しました。")


if __name__ == "__main__":
  main()