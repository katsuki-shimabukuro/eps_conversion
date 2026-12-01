from pathlib import Path
import openpyxl
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.utils import column_index_from_string, get_column_letter


def parse_column(col_input: str) -> int:
  """列の指定（A, B... または 1, 2...）を列番号に変換する"""
  col_input = col_input.strip()
  if col_input.isdigit():
    return int(col_input)
  return column_index_from_string(col_input.upper())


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

      # 4. 散布図（点のみ）の作成と黄金比（縦1 : 横1.6）の設定
      chart = ScatterChart()
      chart.height = 10  # cm
      chart.width = 16  # cm (1 : 1.6)
      chart.x_axis.title = x_title
      chart.y_axis.title = y_title
      chart.legend = None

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

      # データと被らない右側（最終列の2つ右・2行目）に配置
      chart_pos = f"{get_column_letter(ws.max_column + 2)}2"
      ws.add_chart(chart, chart_pos)

    wb.save(file_path)
    print(f"完了: {file_path.name}")

  print("すべての処理が完了しました。")


if __name__ == "__main__":
  main()