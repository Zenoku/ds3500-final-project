> 历史 Ames 原型说明。当前正式 Boston 应用请使用根目录 README 和 [Boston 接入说明](BOSTON_INTEGRATION.md)。以下旧命令、字段和数据源不适用于当前默认应用。

# Person 3 — Model insights and comparable homes

你的部分已实现为独立模块，可挂到团队 FastAPI 应用，也可单独运行。它包含真实模型评估结果的展示，以及从 SQLite 查询真实 Ames 成交记录的功能。

## 1. 已完成的功能

| 功能 | 实现位置 | 用户能做什么 |
|---|---|---|
| `GET /model-info` | `person3/router.py`、`person3/export.py` | 查看模型标识、MAE、RMSE、R²、特征重要性和测试集预测/真实值 |
| `GET /comparables` | `person3/router.py`、`person3/database.py` | 筛选同一社区、相同卧室数、面积接近的实际成交房源 |
| `GET /comparables/neighborhoods` | `person3/router.py` | 获取数据库里实际存在的社区，供下拉框使用 |
| 模型分析页面 | `person3/ui.py` | 查看特征重要性条形图、预测值对实际值散点图 |
| 相似房源页面 | `person3/ui.py` | 输入社区、面积、卧室数、容差，查看真实成交记录表 |
| SQLite 导入 | `scripts/import_comparables.py` | 把 Kaggle CSV 的所需字段导入 `comparable_homes` 表 |
| 测试 | `tests/test_person3.py` | 验证筛选、边界、排序、非法输入、真实评估指标和错误处理 |

没有实现 Person 1 的正式 `/predict`，也没有修改 Person 2 的预测历史表。`scripts/demo_model_report.py` 只是用于单独验证页面的演示工具，其模型明确标为 DEMO ONLY；团队最终展示时必须替换成 Person 1 正式模型的评估结果。

## 2. 单独运行你的部分

在仓库根目录运行，推荐 Python 3.11（本次也在 Python 3.9.6 验证）：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-person3.txt
python -m scripts.download_ames
python -m scripts.import_comparables
python -m scripts.demo_model_report
python -m pytest -q
```

若 `data/raw/AmesHousing.csv` 已存在，跳过下载命令。Windows 激活命令为 `.venv\Scripts\activate`。

数据来源是你们确定的页面：
https://www.kaggle.com/datasets/shashanknecrothapa/ames-housing-dataset

如果下载接口不可用，手动在该页面下载 ZIP，将其中的 `AmesHousing.csv` 放进 `data/raw/`。原始数据由 Dean De Cock 整理，描述 Ames, Iowa 在 2006–2010 年的 2,930 条住宅成交。引用：De Cock (2011), *Ames, Iowa: Alternative to the Boston Housing Data as an End of Semester Regression Project*, Journal of Statistics Education, DOI: 10.1080/10691898.2011.11889627。

终端一（API）：

```bash
source .venv/bin/activate
python -m uvicorn person3.api:app --port 8013
```

终端二（页面）：

```bash
source .venv/bin/activate
python -m streamlit run person3/ui.py --server.port 8513
```

打开 http://localhost:8513；接口文档：http://127.0.0.1:8013/docs。

默认 SQLite：`data/housing.sqlite3`；默认评估文件：`models/model_info.json`。生成的数据库和评估文件不提交 Git，通过脚本复现；CSV 也由下载脚本获取。

## 3. 与 Person 1 接入：导出正式模型评估结果

Person 1 完成训练后，在训练脚本中调用：

```python
from person3.export import export_model_info

# model 是已经 fit 的完整 sklearn 模型/预处理 Pipeline。
# X_test 是它实际接收的原始特征 DataFrame，y_test 是同一批房屋的真实价格。
# 两者必须与正式评估划分一致，不能使用训练集冒充测试集。
export_model_info(
    model=model,
    X_test=X_test,
    y_test=y_test,
    output_path="models/model_info.json",
    model_id="ames-final-rf-v1",
    model_name="Random Forest",
    split_description="80/20 holdout, random_state=3500",
)
```

导出函数会计算真实 MAE、RMSE、R² 和 permutation importance，也会导出真实测试集散点数据。它支持 sklearn LinearRegression 或 RandomForest 等模型；包含类别特征时，传完整预处理 Pipeline 即可。函数不会训练模型，也不能代替调用方保证测试集未参与训练。

`model_id` 要与 `/predict` 使用的正式模型版本一致。更新模型时，同时重新导出评估文件。为避免读到写了一半的 JSON，导出函数以原子替换方式更新文件。模型指标和重要性使用全部测试样本；散点图最多保留 2,000 点以控制响应大小。测试样本数与散点图点数均在页面显示。

特征重要性采用 **测试集 permutation importance**：打乱一列，记录 R² 下降多少，重复 5 次，固定 seed 3500。它可比较模型对数值特征和社区这类原始类别特征的依赖，不是百分比。负值可以出现，不代表房价会下降；相关特征会分摊重要性。它描述模型关联，不是房屋改造的因果回报。官方方法说明：https://scikit-learn.org/stable/modules/permutation_importance.html

## 4. 挂到团队 FastAPI 应用

在团队已有 `app = FastAPI()` 之后加入：

```python
from person3.router import build_insights_router

app.include_router(build_insights_router(
    db_path="data/housing.sqlite3",
    model_info_path="models/model_info.json",
))
```

不用启动第二个 API。路径也可用团队项目根目录组成绝对路径。独立开发服务器支持 `HOUSE_DB_PATH`、`MODEL_INFO_PATH` 环境变量。Router 不创建/替换预测历史表，不加载模型、不训练。

接口示例：

```text
GET /model-info
GET /comparables/neighborhoods
GET /comparables?neighborhood=NAmes&living_area=1500&bedrooms=3&size_tolerance=0.2&limit=10
```

最后一个查询会筛选 `NAmes`、3 卧室、面积在 1,200–1,800 平方英尺（含边界）的记录；按面积绝对差排序，再按 PID 排序保证结果稳定。`limit` 允许 1–50；面积容差允许 0–0.5；卧室数精确匹配。未知社区或没有匹配记录时返回 200 和空列表；非法参数返回 422；未导入数据库或未导出评估文件时相关端点返回 503，不编造默认结果。

## 5. 与 Person 2 接入：同一个 SQLite 文件、不同表

导入时指定团队同一个 SQLite 路径即可：

```bash
python -m scripts.import_comparables --csv data/raw/AmesHousing.csv --db data/housing.sqlite3
```

- Person 2 负责 `predictions` 表：用户输入、预测价、时间。
- Person 3 负责 `comparable_homes` 表：历史实际成交和房屋属性。
- 二者可以在同一 SQLite 文件共存；导入脚本不操作 `predictions`。
- 重复导入默认拒绝。需要重建时，显式加 `--replace`，只替换 `comparable_homes`。
- 数据库中的 `source_id` 是 Ames PID，按字符串保留，不是预测历史记录 ID。

导入字段：

| CSV 字段 | SQLite 字段 |
|---|---|
| PID | source_id |
| Neighborhood | neighborhood |
| Gr Liv Area | living_area |
| Bedroom AbvGr | bedrooms |
| Full Bath | bathrooms |
| Year Built | year_built |
| Overall Qual | overall_quality |
| Yr Sold | sale_year |
| SalePrice | sale_price |

查询使用带参数的 SQL，建有 `(neighborhood, bedrooms, living_area)` 索引；API 只读连接并在查询后关闭。相似房源可包含模型测试集中的记录，它们只是展示背景数据，不被重新用来训练或计算该预测的正确性，也不作为额外模型输入。

## 6. 接入团队 Streamlit

团队已有页面入口可以调用：

```python
from person3.ui import render_insights

# Streamlit 主入口统一 set_page_config；此函数不会重复设置。
render_insights(api_url="http://127.0.0.1:8000")
```

也可在团队页面导航中调用该函数，或从一个 `pages/3_Model_Insights.py` 文件导入。所有数据均经 HTTP API 获取；页面不直接读 SQLite 或模型文件。

## 7. 测试和缓存

```bash
python -m pytest -q
```

20 个测试用例覆盖：同社区/同卧室/面积范围、含边界筛选、稳定排序、条数限制、无匹配结果、SQL 注入字串、缺失/非法参数、NaN/Infinity、模型指标和实际预测一致、报告更新可见、损坏报告、缺失数据库不产生空文件、导入保留 PID/历史表、重复导入保护、错误数据不覆盖现有数据。

本版本不启用缓存：ML track 中缓存可选。每个请求读取当前 JSON/SQLite，因此新评估文件或重导入数据会在下次请求立即生效，不需要维护失效规则。若以后加缓存，必须将社区、面积、卧室、容差、条数等影响结果的参数都放进 key，并加入数据版本或 TTL。

## 8. 你演示时可以这样讲

1. 在 Model insights 展示模型名称和版本，解释 MAE 是平均绝对误差、RMSE 更重视大误差、R² 衡量相对均值基线的拟合表现。
2. 展示重要性图，解释条形越大表示该模型越依赖该特征，不能直接解释为因果影响。
3. 展示散点图：横轴真实成交价、纵轴预测价，越靠近虚线代表误差越小。
4. 切换 Comparable homes，输入 NAmes、1,500 平方英尺、3 卧室、±20%，显示从 SQLite 查到的实际成交。
5. 缩窄面积容差，演示房源数量/结果变化，说明历史实际价格与预测价格的区别。

待团队合并时：由 Person 1 提供正式模型报告，确认你们所有页面使用同一个 API 地址，再在实际展示电脑上完整运行。课程要求由你理解、解释并继续维护自己负责的代码；这份实现和自动化测试不代表老师已确认个人贡献。

可选的页面端到端检查（先启动 API 并准备上述演示数据）：

```bash
python -m scripts.smoke_ui
```

它使用 Streamlit AppTest 操作页面，并真实通过 HTTP 获取指标和提交相似房源查询；不要求手动打开浏览器。

## 9. 页面视觉与滚动动效

`person3/design.py` 提供首屏排版与本地 SVG 房屋插画；`person3/insights.css` 提供浅色卡片、渐变标题、悬停反馈与原生 CSS 滚动动画。`.streamlit/config.toml` 设置独立演示的浅色主题。接入共享应用时保留这些文件，并与团队统一主题。

- 首屏房屋有轻微浮动、背景光晕和入场动画。
- 支持 CSS view timelines 的浏览器在滚动时对指标/图表/搜索卡片执行淡入、上移和轻微缩放；不支持时直接显示完整内容。
- 尊重系统 `prefers-reduced-motion`，开启减少动态效果时停止动画。
- 不注入 JavaScript，不使用外部字体、图片请求或额外动效库。
- 图表保留真实 API 数据、悬停价格信息，散点图支持平移/缩放；重要性图显示重复置换结果的 ±1 标准差。

验证：接口测试与 live-HTTP 页面 smoke test 通过；浏览器中检查首屏、图表，并实际滚动验证图表容器的透明度由约 0.165 变为 1。
