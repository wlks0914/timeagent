# TimeAgent 五大研究主軸文獻庫（含繁體中文精要導讀、全文翻譯與原論文圖片）

存放位置：`/Users/wlk/timeagent/papers/`  
整理時間：2026-11-23  
收錄文獻：**22 篇**（**22/22 原版全文 PDF 全數收齊並驗證**，全數皆附 `<檔名>_zh-TW.md` 繁體中文精要導讀與全文翻譯：每份 `*_zh-TW.md` 皆包含上方精要筆記（中英標題、完整摘要繁中翻譯、核心方法／架構、實驗結論與對 TimeAgent 的借鏡）與下方完整論文全文逐段繁中翻譯，含正文、數學公式、表格、圖說、附錄與英文 References；並已自原版 PDF 完整抽取並嵌入 **128 張 200 DPI PNG 原論文圖片**（含點陣圖、純向量圖及附錄圖，置於各研究主軸 `images/<論文檔名>/` 目錄下並嵌入對應圖說正上方；`UncertaintyAware_MSRCPSP_ETASR2026` 經逐頁確認原文僅含表格而無圖表））

---

## 一、五大研究主軸文獻與繁中精要導讀暨全文翻譯總表（22 篇）

### 01_純LLM排程失效基準（3 篇 PDF ＋ 3 篇繁中翻譯）
1. **SCHEDBench** (EMNLP 2026 Findings) — *SCHEDBench: A Benchmark for Evaluating LLM Constraint Faithfulness in Natural-Language Combinatorial Scheduling*  
   - 原文 PDF：[SCHEDBench_arXiv2608.00991.pdf](./01_純LLM排程失效基準/SCHEDBench_arXiv2608.00991.pdf) ｜ 繁中翻譯：[SCHEDBench_arXiv2608.00991_zh-TW.md](./01_純LLM排程失效基準/SCHEDBench_arXiv2608.00991_zh-TW.md)
2. **R-ConstraintBench** (2025) — *R-ConstraintBench: Evaluating LLMs on NP-Complete Scheduling*  
   - 原文 PDF：[R-ConstraintBench_arXiv2508.15204.pdf](./01_純LLM排程失效基準/R-ConstraintBench_arXiv2508.15204.pdf) ｜ 繁中翻譯：[R-ConstraintBench_arXiv2508.15204_zh-TW.md](./01_純LLM排程失效基準/R-ConstraintBench_arXiv2508.15204_zh-TW.md)
3. **NATURAL PLAN** (Google DeepMind, 2024) — *NATURAL PLAN: Benchmarking LLMs on Natural Language Planning*  
   - 原文 PDF：[NATURAL_PLAN_arXiv2406.04520.pdf](./01_純LLM排程失效基準/NATURAL_PLAN_arXiv2406.04520.pdf) ｜ 繁中翻譯：[NATURAL_PLAN_arXiv2406.04520_zh-TW.md](./01_純LLM排程失效基準/NATURAL_PLAN_arXiv2406.04520_zh-TW.md)

### 02_LLM與CP-SAT混合求解（6 篇 PDF ＋ 6 篇繁中翻譯）
4. **'I Want It That Way'** (ACM / Microsoft Research, 2024) — *'I Want It That Way': Enabling Interactive Decision Support Using Large Language Models and Constraint Programming*  
   - 原文 PDF：[I_Want_It_That_Way_arXiv2312.06908.pdf](./02_LLM與CP-SAT混合求解/I_Want_It_That_Way_arXiv2312.06908.pdf) ｜ 繁中翻譯：[I_Want_It_That_Way_arXiv2312.06908_zh-TW.md](./02_LLM與CP-SAT混合求解/I_Want_It_That_Way_arXiv2312.06908_zh-TW.md)
5. **Agentic CP Modeling** (2026) — *Agentic AI-Assisted Modeling for Production Scheduling: Assessment in Constraint Programming*  
   - 原文 PDF：[Agentic_CP_Modeling_arXiv2610.10184.pdf](./02_LLM與CP-SAT混合求解/Agentic_CP_Modeling_arXiv2610.10184.pdf) ｜ 繁中翻譯：[Agentic_CP_Modeling_arXiv2610.10184_zh-TW.md](./02_LLM與CP-SAT混合求解/Agentic_CP_Modeling_arXiv2610.10184_zh-TW.md)
6. **DARC** (MDPI Energies, 2026) — *DARC: A Constraint-Diagnostic LLM Agent Framework for Day-Ahead Dispatch of Campus-Level Integrated Energy Microgrids Under Natural-Language Preferences and Forecast Uncertainty*  
   - 原文 PDF：[DARC_Energies2026.pdf](./02_LLM與CP-SAT混合求解/DARC_Energies2026.pdf) ｜ 繁中翻譯：[DARC_Energies2026_zh-TW.md](./02_LLM與CP-SAT混合求解/DARC_Energies2026_zh-TW.md)
7. **FJSP-E2E** (Elsevier Journal of Manufacturing Systems, 2026) — *FJSP-E2E: A process-verified framework for automatic scheduling-model reconfiguration in smart manufacturing*  
   - 原文 PDF：[FJSP-E2E_JMSY2026.pdf](./02_LLM與CP-SAT混合求解/FJSP-E2E_JMSY2026.pdf) ｜ 繁中翻譯：[FJSP-E2E_JMSY2026_zh-TW.md](./02_LLM與CP-SAT混合求解/FJSP-E2E_JMSY2026_zh-TW.md)
8. **Hybrid Task Planning & CP** (Elsevier Robotics and Autonomous Systems, 2026) — *Hybrid task planning and scheduling in heterogeneous multi-agent systems based on LLMs and constraint programming*  
   - 原文 PDF：[Hybrid_Task_Planning_CP_RAS2026.pdf](./02_LLM與CP-SAT混合求解/Hybrid_Task_Planning_CP_RAS2026.pdf) ｜ 繁中翻譯：[Hybrid_Task_Planning_CP_RAS2026_zh-TW.md](./02_LLM與CP-SAT混合求解/Hybrid_Task_Planning_CP_RAS2026_zh-TW.md)
9. **Multi-Constraint Spatiotemporal Planning** (IEEE ICRA, 2026) — *A Natural Language Interface for Multi-Constraint Spatiotemporal Planning via LLM-Parameterized Mixed-Integer Scheduling and A\**  
   - 原文 PDF：[MultiConstraint_Spatiotemporal_ICRA2026.pdf](./02_LLM與CP-SAT混合求解/MultiConstraint_Spatiotemporal_ICRA2026.pdf) ｜ 繁中翻譯：[MultiConstraint_Spatiotemporal_ICRA2026_zh-TW.md](./02_LLM與CP-SAT混合求解/MultiConstraint_Spatiotemporal_ICRA2026_zh-TW.md)

### 03_個人行事曆與行為感測（4 篇 PDF ＋ 4 篇繁中翻譯）
10. **Horae** (ACM, 2026) — *Demo: Can AI Agents Adapt to Your Daily Life? Horae, a Behavior-Aware Scheduler Grounded in Mobile Sensing*  
    - 原文 PDF：[Horae_BehaviorAware_ACM2026.pdf](./03_個人行事曆與行為感測/Horae_BehaviorAware_ACM2026.pdf) ｜ 繁中翻譯：[Horae_BehaviorAware_ACM2026_zh-TW.md](./03_個人行事曆與行為感測/Horae_BehaviorAware_ACM2026_zh-TW.md)
11. **Togedule** (ACM CSCW / PACMHCI, 2025) — *Togedule: Scheduling Meetings with Large Language Models and Adaptive Representations of Group Availability*  
    - 原文 PDF：[Togedule_ACM2025.pdf](./03_個人行事曆與行為感測/Togedule_ACM2025.pdf) ｜ 繁中翻譯：[Togedule_ACM2025_zh-TW.md](./03_個人行事曆與行為感測/Togedule_ACM2025_zh-TW.md)
12. **CalBench** (2026) — *CalBench: Evaluating Coordination-Privacy Trade-offs in Multi-Agent LLMs*  
    - 原文 PDF：[CalBench_arXiv2605.09823.pdf](./03_個人行事曆與行為感測/CalBench_arXiv2605.09823.pdf) ｜ 繁中翻譯：[CalBench_arXiv2605.09823_zh-TW.md](./03_個人行事曆與行為感測/CalBench_arXiv2605.09823_zh-TW.md)
13. **Trust-Aware AI Scheduling** (IEEE ICCPCT, 2026) — *Trust-Aware AI Scheduling with Confidence Calibration and Failure Handling*  
    - 原文 PDF：[TrustAware_AI_Scheduling_ICCPCT2026.pdf](./03_個人行事曆與行為感測/TrustAware_AI_Scheduling_ICCPCT2026.pdf) ｜ 繁中翻譯：[TrustAware_AI_Scheduling_ICCPCT2026_zh-TW.md](./03_個人行事曆與行為感測/TrustAware_AI_Scheduling_ICCPCT2026_zh-TW.md)

### 04_專案DAG與動態重排（5 篇 PDF ＋ 5 篇繁中翻譯）
14. **Uncertainty-Aware MS-RCPSP** (ETASR, 2026) — *Uncertainty-Aware Construction of Semantic Scheduling Instances from Incomplete Software Artifacts*  
    - 原文 PDF：[UncertaintyAware_MSRCPSP_ETASR2026.pdf](./04_專案DAG與動態重排/UncertaintyAware_MSRCPSP_ETASR2026.pdf) ｜ 繁中翻譯：[UncertaintyAware_MSRCPSP_ETASR2026_zh-TW.md](./04_專案DAG與動態重排/UncertaintyAware_MSRCPSP_ETASR2026_zh-TW.md)
15. **MoSAIC** (2026) — *MoSAIC: Learning DAG Scheduling Heuristics from Optimal Schedules through Motif-Aware Recovery and LLM-Guided Reasoning*  
    - 原文 PDF：[MoSAIC_arXiv2610.15205.pdf](./04_專案DAG與動態重排/MoSAIC_arXiv2610.15205.pdf) ｜ 繁中翻譯：[MoSAIC_arXiv2610.15205_zh-TW.md](./04_專案DAG與動態重排/MoSAIC_arXiv2610.15205_zh-TW.md)
16. **Automated Priority Rule Design for RCPSP** (2026) — *Automated Priority Rule Design for the Resource-Constrained Project Scheduling Problem: A Large Language Model-Guided Population-Based Search*  
    - 原文 PDF：[Automated_Priority_Rule_RCPSP_arXiv2609.03754.pdf](./04_專案DAG與動態重排/Automated_Priority_Rule_RCPSP_arXiv2609.03754.pdf) ｜ 繁中翻譯：[Automated_Priority_Rule_RCPSP_arXiv2609.03754_zh-TW.md](./04_專案DAG與動態重排/Automated_Priority_Rule_RCPSP_arXiv2609.03754_zh-TW.md)
17. **R-MALS** (IEEE IJCNN, 2026) — *R-MALS: Role-Specialized Multi-Agent Scheduling with LLMs under Dynamic Disruptions*  
    - 原文 PDF：[R-MALS_IJCNN2026.pdf](./04_專案DAG與動態重排/R-MALS_IJCNN2026.pdf) ｜ 繁中翻譯：[R-MALS_IJCNN2026_zh-TW.md](./04_專案DAG與動態重排/R-MALS_IJCNN2026_zh-TW.md)
18. **Disturbance-Aware Closed-Loop Rescheduling** (IEEE AIITA, 2026) — *Disturbance-Aware Closed-Loop Rescheduling for Airport Ground Operations Via LLM-Enhanced Decision Support*  
    - 原文 PDF：[DisturbanceAware_Rescheduling_AIITA2026.pdf](./04_專案DAG與動態重排/DisturbanceAware_Rescheduling_AIITA2026.pdf) ｜ 繁中翻譯：[DisturbanceAware_Rescheduling_AIITA2026_zh-TW.md](./04_專案DAG與動態重排/DisturbanceAware_Rescheduling_AIITA2026_zh-TW.md)

### 05_MCP與Portable_Skills（4 篇 PDF ＋ 4 篇繁中翻譯）
19. **Agent Skills Survey** (ACM Agent Skills '26, 2026) — *Agent Skills for Large Language Models: Architecture, Acquisition, Security, and the Path Forward*  
    - 原文 PDF：[Agent_Skills_Survey_arXiv2602.12430.pdf](./05_MCP與Portable_Skills/Agent_Skills_Survey_arXiv2602.12430.pdf) ｜ 繁中翻譯：[Agent_Skills_Survey_arXiv2602.12430_zh-TW.md](./05_MCP與Portable_Skills/Agent_Skills_Survey_arXiv2602.12430_zh-TW.md)
20. **BioCodex** (ACM, 2026) — *BioCodex: HPC-Native Agentic Genomics Workflows via MCP RunSpecs and Asynchronous Slurm Execution*  
    - 原文 PDF：[BioCodex_MCP_ACM2026.pdf](./05_MCP與Portable_Skills/BioCodex_MCP_ACM2026.pdf) ｜ 繁中翻譯：[BioCodex_MCP_ACM2026_zh-TW.md](./05_MCP與Portable_Skills/BioCodex_MCP_ACM2026_zh-TW.md)
21. **TPS-Bench** (2025) — *TPS-Bench: Evaluating AI Agents' Tool Planning & Scheduling Abilities in Compounding Tasks*  
    - 原文 PDF：[TPS-Bench_arXiv2511.01527.pdf](./05_MCP與Portable_Skills/TPS-Bench_arXiv2511.01527.pdf) ｜ 繁中翻譯：[TPS-Bench_arXiv2511.01527_zh-TW.md](./05_MCP與Portable_Skills/TPS-Bench_arXiv2511.01527_zh-TW.md)
22. **Protocol-Aware DAG Orchestration** (IEEE ECAI, 2026) — *A Protocol-Aware DAG-Based Multi-Agent Orchestration Framework for Intelligent Tourism Assistants*  
    - 原文 PDF：[ProtocolAware_DAG_ECAI2026.pdf](./05_MCP與Portable_Skills/ProtocolAware_DAG_ECAI2026.pdf) ｜ 繁中翻譯：[ProtocolAware_DAG_ECAI2026_zh-TW.md](./05_MCP與Portable_Skills/ProtocolAware_DAG_ECAI2026_zh-TW.md)
