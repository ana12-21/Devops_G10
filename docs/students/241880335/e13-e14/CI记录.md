# CI 记录：main @ c765136

记录人：241880335（何刘磊）。查询时间 2026-12-08，数据来自 GitHub Actions API。

## 结论

`main` 上提交 `c76513690a5d922459b197176d98baf7c398f9b7`（PR #21 合并提交，2026-11-20 20:49 北京时间）触发了三条工作流，**全部 success**：

| 工作流 | 运行 ID | 结论 |
|---|---|---|
| E7 A quality gate | 44738956757 | success |
| E8-E10 teaching validation | 44738956831 | success |
| E11-E12 integration | 44738956838 | success |

## 四容器是在 CI 里跑过的

`E11-E12 integration` 的作业 `e11e12-integration`（job 136297397618）共 8 个步骤，其中第 5 步就是 **`E14 four-service integration`**：

| 步骤 | 开始 | 结束 | 结论 |
|---|---|---|---|
| Contracts and integration | 12:49:34 | 12:49:50 | success |
| **E14 four-service integration** | 12:49:50 | 12:50:12 | **success** |
| upload-artifact | 12:50:12 | 12:50:13 | success |

这一步做的事：`docker compose up -d --wait` 起四个角色，跑 `orchestrate.py` 五阶段，再逐个重算产物 SHA256 并断言 `E14_CI_HASHES=PASS`。

## 两处需要更正的说法

1. **“四容器未在 CI 跑过”不成立。** 它跑过，而且是通过的。
2. **“没有 e13e14.yml”成立，但不是缺陷。** E14 的步骤并入了 `e11e12.yml`，理由是四容器依赖同一个镜像和同一套契约测试，合并成一个作业可以复用构建缓存；单独开一个工作流会把镜像构建重复一遍。

## 一个限制

该次运行的 artifact 已过 14 天保留期（11-20 创建），现在无法下载。运行记录本身仍在，可用 `gh run view 44738956838` 复现查询。

## 本地与远端的关系

本地 `main` 比 `origin/main` 多若干提交（含 C4 探针、证据与文档），尚未推送；因此上述 CI 记录对应的是 `c765136`，不包含这些新提交。新提交推送后会再触发一轮。

## 复现查询

```bash
gh run list --workflow=e11e12.yml --limit 3
gh run view 44738956838 --json headSha,conclusion,jobs
gh api repos/ana12-21/Devops_G10/actions/runs/44738956838/jobs
```
