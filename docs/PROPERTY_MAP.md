# Property recommendation map — 独立新功能

用户选中一套 Ames 历史成交房屋后，系统推荐两套具有相似房屋特征的其他房源，并在可拖动、缩放且带街道名称的地图中显示三枚大头针。

## 使用与演示

蓝色是当前房屋，橙色和紫色是推荐房源，浅蓝色小点是其他可选房屋。通过下拉框或点击地图标记选择房屋，重新计算两套推荐；悬停显示 PID、面积、卧室数、社区与历史成交价。地图支持拖动、滚轮/双指缩放和右上角加减按钮。地图下方显示每套推荐的相似原因和近似直线距离。

这不是当前在售房源搜索：价格是 2006–2010 年的实际成交价。街道底图是在线地图提供方现有数据，不代表当年的街道记录；街道名称会按缩放等级由底图加载，文字会随避让规则隐藏/出现，不保证每个缩放级别所有道路都显示。底图需要联网，局部 API 数据不会发送给其他用户。

## 数据与真实位置

训练/房屋属性仍来自你们选定的 Kaggle AmesHousing.csv。该 CSV 本身没有经纬度，因此按 PID 补充 AmesHousing 包的 `ames_geo` 数据，固定源版本：

https://github.com/topepo/AmesHousing/tree/4fe17239bf753268defc8c2fa7c055a10e97fe2d

来源 README 明确标为 **approximate longitude and latitude**。本功能始终标注近似位置，不将其称为精确门牌地址；不为缺失记录生成坐标。将两个来源的 PID 补齐为十位字符串后匹配，只导入成功匹配的房屋。所选 Kaggle 版本中 2,930 套房屋匹配了 2,918 套；另外 12 套不显示在地图，仍可在原始房源表中查询。坐标保存在独立 `property_locations` 表，不更改训练数据和其他成员的预测历史。

## 运行

先按 docs/PERSON3.md 准备环境、下载 Kaggle 数据并导入 comparable_homes，然后：

```bash
python -m pip install -r requirements-person3.txt
python -m scripts.import_coordinates
python -m uvicorn person3.api:app --port 8013
```

另一个终端单独运行地图（便于演示这个独立功能）：

```bash
python -m streamlit run person3/map_page.py --server.port 8514
```

打开 http://localhost:8514 。原有 person3/ui.py 也有第三个 `Explore map` 标签页。导入脚本需要联网下载固定版本的坐标数据；首次安装增加 pydeck 和 rdata 依赖。坐标表可从同一固定来源重建，导入前验证重复 PID、缺失值和 Ames 范围，不合格数据不会覆盖现有坐标表。

## 推荐逻辑

先排除当前房屋和无坐标房屋。若同社区至少有两套其他房屋，只在该社区中推荐；否则扩展到其他社区并在界面提示。按以下可解释的启发式分数从低到高排序：

```text
面积相对差
+ 0.35 × 卧室数量差
+ 0.20 × 质量等级差
+ 0.10 × 建造年份差 / 20
+ 0.25 × 不同社区的惩罚
```

同分时先看近似直线距离，再按 PID 稳定排序。这些权重是透明的初始设计，不是经过用户偏好验证的“最优推荐算法”。不以成交价排序，避免把“相似”简单等同于“同价”；不使用模型预测概率或虚构匹配百分比。返回最多两套不同房屋；不足两套时如实返回可用数量，不重复自己凑数。推荐下显示面积、卧室、质量差异与距离。

## API 和集成

- `GET /properties?neighborhood=NAmes`：返回已匹配坐标的房屋列表和全库坐标覆盖率；不传社区时返回全部已匹配房屋。
- `GET /properties/{source_id}/recommendations`：返回选中的房屋、最多两套推荐、推荐依据和坐标精度说明。
- 查询使用参数化 SQL；不存在或无坐标 PID 返回 404；不合法 PID 返回 422；未准备表时返回 503。

接入共享 FastAPI：

```python
from person3.property_map import build_property_map_router
app.include_router(build_property_map_router("data/housing.sqlite3"))
```

接入共享 Streamlit：

```python
from person3.map_ui import render_property_map
from person3.ui import request_data
render_property_map("http://127.0.0.1:8000", request_data)
```

这里用 **PyDeck + CARTO/OpenStreetMap 街道底图**实现大头针、街道名、点击和缩放；原有 Altair 继续负责模型分析图表。Altair 可以绘制地理形状和点，但它不是本功能的在线街道底图引擎。所有大头针 SVG 由本地代码生成，不依赖外部图标请求。地图控件的点击事件使用 Streamlit 官方 `on_select` 回调更新选中房屋状态。

## 验证

```bash
python -m pytest -q
# 先准备数据并启动 API，再执行：
python -m scripts.smoke_map
python -m scripts.smoke_ui
```

地图相关测试涵盖 PID 关联、缺失坐标排除、两套推荐与排除自身、价格不影响排序、社区不足时扩展、仅剩一套时不凑数、SQL 参数安全、三个本地大头针、带道路标注的地图样式、坐标错误不覆盖数据、距离计算、marker 回调。页面 smoke test 经真实 HTTP 检查地图渲染、选中房屋状态切换、社区过滤。

该分支基于已有 Person 3 分支，是独立的地图功能改动；应分别 review，再按依赖顺序合并。正式演示前在老师看到的浏览器、网络和电脑上复查底图与街道名加载。
