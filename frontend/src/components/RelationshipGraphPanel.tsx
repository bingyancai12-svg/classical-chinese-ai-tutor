"use client";

import React, { useMemo, useState } from "react";
import { Lock, Network, Users } from "lucide-react";
import type {
  CharacterProfile,
  RelationEdge,
  VisibleKnowledgeGraph,
} from "@/types/literary";

interface RelationshipGraphPanelProps {
  actNumber: number;
  graph: VisibleKnowledgeGraph | null;
  hasKnowledgeGraph: boolean;
}

const RELATION_STYLE: Record<
  RelationEdge["relation_type"],
  { color: string; label: string; dashed?: boolean }
> = {
  rival: { color: "#dc2626", label: "敵對／衝突" },
  ally: { color: "#0f766e", label: "拉攏／護衛" },
  secret: { color: "#d97706", label: "私密暗線", dashed: true },
  counsel: { color: "#2563eb", label: "獻策進諫" },
  kinship: { color: "#7c3aed", label: "宗親血緣" },
};

const CURATED_EDGE_GEOMETRY: Record<
  string,
  { cx: number; cy: number; shortLabel: string }
> = {
  rel_caowushang_betray: { cx: 360, cy: 48, shortLabel: "曹無傷暗中告密" },
  rel_fanzeng_xiangyu: { cx: 24, cy: 205, shortLabel: "亞父苦諫急擊" },
  rel_fanzeng_yujue: { cx: 266, cy: 310, shortLabel: "三舉玉玦·舞劍" },
  rel_xiangbo_kin: { cx: 248, cy: 175, shortLabel: "季父叔姪" },
  rel_xiangbo_zhangliang_secret: {
    cx: 396,
    cy: 386,
    shortLabel: "救命之恩·夜報",
  },
  rel_liubang_xiangbo_marriage: {
    cx: 454,
    cy: 170,
    shortLabel: "兄事項伯·結親",
  },
  rel_fankuai_guard: { cx: 706, cy: 266, shortLabel: "闖帳護主·義責" },
  rel_zhangliang_stay: { cx: 478, cy: 214, shortLabel: "護主脫險·獻璧" },
};

export default function RelationshipGraphPanel({
  actNumber,
  graph,
  hasKnowledgeGraph,
}: RelationshipGraphPanelProps) {
  const [selectedEdge, setSelectedEdge] = useState<RelationEdge | null>(null);
  const [selectedNode, setSelectedNode] = useState<CharacterProfile | null>(
    null
  );
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null);

  const charNameMap = useMemo(() => {
    const m = new Map<string, string>();
    graph?.nodes.forEach((n) => m.set(n.id, n.name));
    return m;
  }, [graph]);

  const layout = useMemo(() => {
    if (!graph) return new Map<string, { x: number; y: number }>();
    const map = new Map<string, { x: number; y: number }>();
    const preset: Record<string, { x: number; y: number }> = {
      xiangyu: { x: 150, y: 140 },
      fanzeng: { x: 150, y: 375 },
      xiangbo: { x: 360, y: 255 },
      liubang: { x: 565, y: 140 },
      zhangliang: { x: 535, y: 295 },
      fankuai: { x: 625, y: 405 },
    };
    graph.nodes.forEach((n, idx) => {
      if (preset[n.id]) {
        map.set(n.id, preset[n.id]);
      } else {
        const angle = (idx / Math.max(1, graph.nodes.length)) * Math.PI * 2;
        map.set(n.id, {
          x: 360 + Math.cos(angle) * 200,
          y: 235 + Math.sin(angle) * 145,
        });
      }
    });
    return map;
  }, [graph]);

  if (!hasKnowledgeGraph || !graph) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[#d9cbb2] bg-[#fbf7ee] p-8 text-center text-sm text-[#6d5f4c]">
        <Network className="mb-2 h-8 w-8 text-[#b5a384]" />
        <p className="font-semibold text-[#3f3629]">
          本篇作品未啟用選填的人物關係圖譜
        </p>
        <p className="mt-1 max-w-md text-xs">
          人物關係圖主要用於多方角力型文本；一般抒情或說理類古文無須關係網即可進行學習與對話。
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#e7dcc7] bg-[#fbf7ee] px-3.5 py-2.5 text-xs">
        <span className="inline-flex items-center gap-1.5 font-semibold text-[#3e3427]">
          <Users className="h-4 w-4 text-[#991b1b]" />
          第 {actNumber} 幕人物關係網（共揭示 {graph.edges.length} 條關係）
        </span>
        <div className="flex flex-wrap gap-2 text-[11px]">
          {Object.entries(RELATION_STYLE).map(([k, v]) => (
            <span key={k} className="inline-flex items-center gap-1">
              <span
                className="inline-block h-2 w-4 rounded-full"
                style={{
                  backgroundColor: v.color,
                  border: v.dashed ? "1px dashed #fff" : undefined,
                }}
              />
              {v.label}
            </span>
          ))}
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-[#e7dcc7] bg-white p-2">
        <svg viewBox="0 0 720 465" className="w-full h-auto">
          <defs>
            {Object.entries(RELATION_STYLE).map(([key, st]) => (
              <marker
                key={key}
                id={`arrow-${key}`}
                viewBox="0 0 10 10"
                refX="8"
                refY="5"
                markerWidth="6"
                markerHeight="6"
                orient="auto-start-reverse"
              >
                <path d="M 0 1 L 10 5 L 0 9 z" fill={st.color} />
              </marker>
            ))}
          </defs>

          {/* Camp zone backdrops */}
          <rect
            x="10"
            y="82"
            width="255"
            height="360"
            rx="16"
            fill="#fef2f2"
            stroke="#fecaca"
            strokeDasharray="4 4"
          />
          <text
            x="138"
            y="104"
            textAnchor="middle"
            className="fill-red-900 text-xs font-bold"
          >
            楚軍陣營（鴻門 · 四十萬）
          </text>

          <rect
            x="292"
            y="185"
            width="136"
            height="145"
            rx="16"
            fill="#fffbeb"
            stroke="#fde68a"
            strokeDasharray="4 4"
          />
          <text
            x="360"
            y="206"
            textAnchor="middle"
            className="fill-amber-900 text-xs font-bold"
          >
            關鍵調停線
          </text>

          <rect
            x="445"
            y="82"
            width="265"
            height="368"
            rx="16"
            fill="#eff6ff"
            stroke="#bfdbfe"
            strokeDasharray="4 4"
          />
          <text
            x="578"
            y="104"
            textAnchor="middle"
            className="fill-blue-900 text-xs font-bold"
          >
            漢軍陣營（霸上 · 十萬）
          </text>

          {/* Edges Layer */}
          {graph.edges.map((edge, idx) => {
            const p1 = layout.get(edge.source_id);
            const p2 = layout.get(edge.target_id);
            if (!p1 || !p2) return null;

            const style = RELATION_STYLE[edge.relation_type];
            const dx = p2.x - p1.x;
            const dy = p2.y - p1.y;
            const len = Math.max(1, Math.hypot(dx, dy));

            const curated = CURATED_EDGE_GEOMETRY[edge.id];
            let cx: number;
            let cy: number;
            if (curated) {
              cx = curated.cx;
              cy = curated.cy;
            } else {
              const curveShift =
                (idx % 2 === 0 ? 1 : -1) * (28 + (idx % 3) * 18);
              const nx = -dy / len;
              const ny = dx / len;
              cx = (p1.x + p2.x) / 2 + nx * curveShift;
              cy = (p1.y + p2.y) / 2 + ny * curveShift;
            }

            const r = 28;
            const sx = p1.x + (dx / len) * r;
            const sy = p1.y + (dy / len) * r;
            const ex = p2.x - (dx / len) * r;
            const ey = p2.y - (dy / len) * r;
            const isSel = selectedEdge?.id === edge.id;
            const isDimmed =
              hoveredNodeId !== null &&
              edge.source_id !== hoveredNodeId &&
              edge.target_id !== hoveredNodeId;

            return (
              <path
                key={`line-${edge.id}`}
                d={`M ${sx} ${sy} Q ${cx} ${cy} ${ex} ${ey}`}
                fill="none"
                stroke={style.color}
                strokeWidth={isSel ? 3.5 : 2}
                strokeDasharray={style.dashed ? "6 4" : undefined}
                markerEnd={`url(#arrow-${edge.relation_type})`}
                opacity={isDimmed ? 0.2 : isSel ? 1 : 0.85}
                className="cursor-pointer transition-opacity duration-200"
                onClick={() => {
                  setSelectedEdge(edge);
                  setSelectedNode(null);
                }}
              />
            );
          })}

          {/* Nodes Layer */}
          {graph.nodes.map((node) => {
            const pos = layout.get(node.id);
            if (!pos) return null;
            const isSel = selectedNode?.id === node.id;
            return (
              <g
                key={node.id}
                className="cursor-pointer"
                onMouseEnter={() => setHoveredNodeId(node.id)}
                onMouseLeave={() => setHoveredNodeId(null)}
                onClick={() => {
                  setSelectedNode(node);
                  setSelectedEdge(null);
                }}
              >
                <circle
                  cx={pos.x}
                  cy={pos.y}
                  r={isSel ? 28 : 24}
                  fill={node.avatar_color}
                  stroke={isSel ? "#fbbf24" : "#ffffff"}
                  strokeWidth={isSel ? 3.5 : 2.5}
                />
                <text
                  x={pos.x}
                  y={pos.y + 4}
                  textAnchor="middle"
                  className="fill-white text-xs font-bold"
                >
                  {node.name}
                </text>
                <rect
                  x={pos.x - 28}
                  y={pos.y + 28}
                  width="56"
                  height="16"
                  rx="4"
                  fill="rgba(255,255,255,0.9)"
                />
                <text
                  x={pos.x}
                  y={pos.y + 39}
                  textAnchor="middle"
                  className="fill-stone-700 text-[10px] font-semibold"
                >
                  {node.courtesy_or_title.split("（")[0]}
                </text>
              </g>
            );
          })}

          {/* Edge Label Pills Layer */}
          {graph.edges.map((edge, idx) => {
            const p1 = layout.get(edge.source_id);
            const p2 = layout.get(edge.target_id);
            if (!p1 || !p2) return null;

            const style = RELATION_STYLE[edge.relation_type];
            const dx = p2.x - p1.x;
            const dy = p2.y - p1.y;
            const len = Math.max(1, Math.hypot(dx, dy));
            const curated = CURATED_EDGE_GEOMETRY[edge.id];

            let cx: number;
            let cy: number;
            if (curated) {
              cx = curated.cx;
              cy = curated.cy;
            } else {
              const curveShift =
                (idx % 2 === 0 ? 1 : -1) * (28 + (idx % 3) * 18);
              const nx = -dy / len;
              const ny = dx / len;
              cx = (p1.x + p2.x) / 2 + nx * curveShift;
              cy = (p1.y + p2.y) / 2 + ny * curveShift;
            }

            const mx = 0.25 * p1.x + 0.5 * cx + 0.25 * p2.x;
            const my = 0.25 * p1.y + 0.5 * cy + 0.25 * p2.y;

            const rawLabel =
              curated?.shortLabel ??
              (edge.label.length > 10
                ? `${edge.label.slice(0, 10)}…`
                : edge.label);
            const isSecret = !edge.visible_to_character_ids.includes("*");
            const displayText = `${isSecret ? "🔒 " : ""}${rawLabel}`;
            const pillW = Math.max(96, displayText.length * 10.5 + 16);
            const isSel = selectedEdge?.id === edge.id;
            const isDimmed =
              hoveredNodeId !== null &&
              edge.source_id !== hoveredNodeId &&
              edge.target_id !== hoveredNodeId;

            return (
              <g
                key={`pill-${edge.id}`}
                opacity={isDimmed ? 0.25 : 1}
                className="cursor-pointer transition-opacity duration-200"
                onClick={() => {
                  setSelectedEdge(edge);
                  setSelectedNode(null);
                }}
              >
                <rect
                  x={mx - pillW / 2}
                  y={my - 11}
                  width={pillW}
                  height="22"
                  rx="7"
                  fill={isSel ? "#fef3c7" : "#ffffff"}
                  stroke={style.color}
                  strokeWidth={isSel ? 1.8 : 1}
                />
                <text
                  x={mx}
                  y={my + 3.5}
                  textAnchor="middle"
                  className="fill-stone-800 text-[10px] font-semibold"
                >
                  {displayText}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Selected Edge or Node Info Card (mapped cleanly to Chinese character names!) */}
      {selectedEdge ? (
        <div className="rounded-xl border border-amber-300 bg-amber-50/85 p-3.5 text-xs text-stone-800">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-bold text-[#7c2d12]">
              {charNameMap.get(selectedEdge.source_id) ?? selectedEdge.source_id} →{" "}
              {charNameMap.get(selectedEdge.target_id) ?? selectedEdge.target_id}
              （第 {selectedEdge.appear_act} 幕登場）：{selectedEdge.label}
            </span>
            {!selectedEdge.visible_to_character_ids.includes("*") && (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-200 px-2 py-0.5 text-[10px] font-semibold text-amber-950">
                <Lock className="h-3 w-3" />
                限定知情（認知隔離）
              </span>
            )}
          </div>
          <p className="mt-1.5 leading-relaxed">{selectedEdge.note}</p>
          <p className="mt-1 text-[11px] font-medium text-[#6d5f4c]">
            知情範圍：
            {selectedEdge.visible_to_character_ids.includes("*")
              ? "公開情節，雙方主要角色皆已知情"
              : `僅限「${selectedEdge.visible_to_character_ids
                  .map((id) => charNameMap.get(id) ?? id)
                  .join("、")}」知情（其餘人物在對話中不會洩漏）`}
          </p>
        </div>
      ) : selectedNode ? (
        <div className="rounded-xl border border-[#dfd2b9] bg-[#fbf7ee] p-3.5 text-xs text-stone-800">
          <div className="font-bold text-[#1f1b16]">
            {selectedNode.name}（{selectedNode.courtesy_or_title}）·{" "}
            {selectedNode.camp}
          </div>
          <p className="mt-1.5 leading-relaxed">
            <span className="font-semibold">性格特徵：</span>
            {selectedNode.personality}
          </p>
          <p className="mt-1 leading-relaxed">
            <span className="font-semibold">核心動機：</span>
            {selectedNode.core_motivation}
          </p>
        </div>
      ) : (
        <p className="text-center text-xs text-[#7c6e59]">
          將游標移至人物節點可聚焦相關連線；點擊節點或關係線條可查看知情範圍。
        </p>
      )}
    </div>
  );
}
