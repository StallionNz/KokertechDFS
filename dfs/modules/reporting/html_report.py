from __future__ import annotations

import datetime as dt
import hashlib
import pathlib
import re
from collections.abc import Mapping, MutableMapping
from json import dumps
from typing import Any, cast

from jinja2 import Environment, FileSystemLoader, select_autoescape
from jinja2.runtime import Undefined

EMBEDDED_REPORT_CSS = """
body {
    font-family: 'Outfit', 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    margin: 0;
    color: #e2e8f0;
    background: radial-gradient(circle at top right, #1e1b4b 0%, #0f172a 100%);
    background-attachment: fixed;
    line-height: 1.6;
}
.page {
    max-width: 1200px;
    margin: 0 auto;
    padding: 40px 24px;
}
.hero {
    background: linear-gradient(135deg, rgba(30, 41, 59, 0.7) 0%, rgba(15, 23, 42, 0.8) 100%);
    border: 1px solid rgba(255, 255, 255, 0.08);
    backdrop-filter: blur(12px);
    border-radius: 24px;
    padding: 40px;
    margin-bottom: 30px;
    position: relative;
    overflow: hidden;
    box-shadow: 0 20px 40px rgba(0,0,0,0.3);
}
.hero::before {
    content: '';
    position: absolute;
    top: -50%;
    left: -50%;
    width: 200%;
    height: 200%;
    background: radial-gradient(circle, rgba(99, 102, 241, 0.1) 0%, transparent 50%);
    pointer-events: none;
}
h1, h2, h3, h4 {
    margin: 0 0 16px;
    color: #f8fafc;
    font-weight: 700;
}
h1 {
    font-size: 2.5rem;
    letter-spacing: -0.025em;
    background: linear-gradient(to right, #ffffff, #94a3b8);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.hero p {
    font-size: 1.1rem;
    color: #94a3b8;
    margin: 0 0 20px;
}

/* Tabs Navigation */
.tabs-nav {
    display: flex;
    gap: 8px;
    background: rgba(30, 41, 59, 0.5);
    border: 1px solid rgba(255, 255, 255, 0.05);
    padding: 6px;
    border-radius: 14px;
    margin-bottom: 30px;
    overflow-x: auto;
}
.tab-btn {
    background: transparent;
    border: none;
    color: #94a3b8;
    padding: 12px 24px;
    font-size: 0.95rem;
    font-weight: 600;
    border-radius: 10px;
    cursor: pointer;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
    white-space: nowrap;
}
.tab-btn:hover {
    color: #ffffff;
    background: rgba(255, 255, 255, 0.03);
}
.tab-btn.active {
    color: #ffffff;
    background: #6366f1;
    box-shadow: 0 4px 14px rgba(99, 102, 241, 0.4);
}
.tab-content {
    display: none;
    animation: fadeIn 0.4s ease-out;
}
.tab-content.active {
    display: block;
}

@keyframes fadeIn {
    from { opacity: 0; transform: translateY(8px); }
    to { opacity: 1; transform: translateY(0); }
}

/* Grid & Metrics */
.grid {
    display: grid;
    gap: 20px;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    margin-bottom: 30px;
}
.card {
    position: relative;
    background: rgba(30, 41, 59, 0.45);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 20px;
    padding: 24px;
    box-shadow: 0 4px 20px rgba(0,0,0,0.15);
    transition: transform 0.3s ease, box-shadow 0.3s ease;
}
.card:hover {
    transform: translateY(-4px);
    box-shadow: 0 8px 30px rgba(0,0,0,0.25);
    border-color: rgba(99, 102, 241, 0.3);
}
.metric {
    text-align: center;
    background: linear-gradient(135deg, rgba(30, 41, 59, 0.6) 0%, rgba(15, 23, 42, 0.6) 100%);
}
.metric h3 {
    font-size: 0.9rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #94a3b8;
    margin-bottom: 8px;
}
.metric .val {
    font-size: 2.2rem;
    font-weight: 800;
    color: #f8fafc;
    line-height: 1;
}

/* Badges */
.badge {
    display: inline-flex;
    align-items: center;
    padding: 6px 12px;
    border-radius: 9999px;
    font-size: 0.75rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    gap: 6px;
    border: 1px solid transparent;
}
.badge.info { background: rgba(99, 102, 241, 0.15); color: #a5b4fc; border-color: rgba(99, 102, 241, 0.3); }
.badge.low { background: rgba(16, 185, 129, 0.15); color: #6ee7b7; border-color: rgba(16, 185, 129, 0.3); }
.badge.medium { background: rgba(245, 158, 11, 0.15); color: #fde047; border-color: rgba(245, 158, 11, 0.3); }
.badge.high { background: rgba(239, 68, 68, 0.15); color: #fca5a5; border-color: rgba(239, 68, 68, 0.3); }
.badge.critical { background: rgba(220, 38, 38, 0.25); color: #fecaca; border-color: rgba(220, 38, 38, 0.5); animation: pulseRed 2s infinite; }

@keyframes pulseRed {
    0% { box-shadow: 0 0 0 0 rgba(220, 38, 38, 0.4); }
    70% { box-shadow: 0 0 0 10px rgba(220, 38, 38, 0); }
    100% { box-shadow: 0 0 0 0 rgba(220, 38, 38, 0); }
}

/* Prioritized Next-Step Recommendations */
.recommendation-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 12px; }
.recommendation-item { border: 1px solid rgba(148, 163, 184, 0.2); border-radius: 12px; padding: 14px 16px; background: rgba(148, 163, 184, 0.05); }
.recommendation-item.priority-critical { border-color: rgba(220, 38, 38, 0.5); }
.recommendation-item.priority-high { border-color: rgba(239, 68, 68, 0.35); }
.recommendation-item.priority-medium { border-color: rgba(245, 158, 11, 0.35); }
.recommendation-head { display: flex; align-items: center; gap: 10px; margin-bottom: 6px; }
.recommendation-detail { margin: 0 0 6px; font-size: 0.9rem; color: #cbd5e1; }
.recommendation-links { display: flex; flex-wrap: wrap; gap: 8px; }
.recommendation-link { font-size: 0.8rem; color: #a5b4fc; text-decoration: none; border: 1px solid rgba(99, 102, 241, 0.3); border-radius: 8px; padding: 2px 10px; }
.recommendation-link:hover { text-decoration: underline; }

/* Artifact Collection Timeline */
.timeline-range { display: flex; flex-wrap: wrap; gap: 6px 24px; margin: 0 0 12px; font-size: 0.8rem; color: #94a3b8; }
.timeline-bands { display: flex; flex-direction: column; gap: 10px; }
.timeline-band { display: grid; grid-template-columns: 180px 1fr; gap: 12px; align-items: center; }
.timeline-band-name { display: flex; align-items: center; gap: 8px; min-width: 0; }
.timeline-band-swatch { flex: 0 0 auto; width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
.timeline-band-label { font-size: 0.82rem; color: #cbd5e1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.timeline-track { position: relative; height: 18px; border-radius: 9px; background: rgba(148, 163, 184, 0.12); overflow: hidden; }
.timeline-bar { position: absolute; top: 3px; height: 12px; border-radius: 6px; min-width: 6px; }
.timeline-axis { display: flex; justify-content: space-between; margin: 8px 0 0 192px; font-size: 0.75rem; color: #94a3b8; }
.timeline-view-toggle { display: inline-flex; gap: 0; border: 1px solid rgba(148, 163, 184, 0.35); border-radius: 8px; overflow: hidden; margin-bottom: 12px; }
.timeline-view-btn { padding: 4px 14px; font-size: 0.78rem; background: transparent; color: #94a3b8; border: none; cursor: pointer; }
.timeline-view-btn.active { background: rgba(99, 102, 241, 0.18); color: #e2e8f0; }
.table-search-input {
    background: rgba(15, 23, 42, 0.6);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 8px;
    color: #f8fafc;
    padding: 6px 12px;
    font-size: 0.85rem;
    margin-right: 10px;
    width: 220px;
    outline: none;
    box-sizing: border-box;
}
.table-search-input:focus {
    border-color: #6366f1;
    box-shadow: 0 0 0 2px rgba(99, 102, 241, 0.2);
}
@media (max-width: 720px) {
    .timeline-band { grid-template-columns: 1fr; }
    .timeline-axis { margin-left: 0; }
}

/* Evidence Chain Tree */
.chain-summary { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin: 0 0 12px; }
.chain-legend { display: flex; flex-wrap: wrap; gap: 6px 16px; margin: 0 0 12px; font-size: 0.78rem; color: #94a3b8; align-items: center; }
.chain-legend-edge { display: inline-block; width: 22px; height: 0; border-top: 2px solid #475569; vertical-align: middle; margin-right: 5px; }
.chain-legend-edge.custody { border-top-color: #fbbf24; }
.chain-legend-node { display: inline-block; width: 10px; height: 10px; border-radius: 3px; border: 1px solid #10b981; background: #0f172a; vertical-align: middle; margin-right: 5px; }
.chain-legend-root { display: inline-block; width: 10px; height: 10px; border-radius: 3px; border: 1px dashed #94a3b8; background: #0f172a; vertical-align: middle; margin-right: 5px; }
.chain-scroll { overflow-x: auto; border: 1px solid rgba(148, 163, 184, 0.15); border-radius: 12px; background: rgba(2, 6, 23, 0.5); padding: 8px; }
.evidence-chain-svg { display: block; min-width: 100%; height: auto; }
.chain-node-link { text-decoration: none; }
.chain-node { cursor: pointer; }
.chain-node rect { transition: filter 0.2s ease; }
.chain-node:hover rect { filter: brightness(1.35); }
.chain-node:focus { outline: none; }
.chain-node:focus rect { filter: brightness(1.35); }
.chain-step { font-size: 0.7rem; padding: 3px 8px; }
.chain-arrow { color: #64748b; font-size: 0.8rem; }
.chain-path { margin-top: 16px; }
@media print {
    .chain-scroll { overflow: visible; border: none; background: none; }
}

/* Forensic Integrity Seal */
.integrity-seal {
    display: flex;
    align-items: center;
    gap: 20px;
    background: linear-gradient(135deg, rgba(16, 185, 129, 0.08) 0%, rgba(4, 120, 87, 0.08) 100%);
    border: 1px solid rgba(16, 185, 129, 0.3);
    border-radius: 20px;
    padding: 24px;
    margin-bottom: 30px;
}
.integrity-seal.tampered {
    background: linear-gradient(135deg, rgba(239, 68, 68, 0.08) 0%, rgba(185, 28, 28, 0.08) 100%);
    border-color: rgba(239, 68, 68, 0.3);
}
.seal-icon {
    font-size: 2.5rem;
    color: #10b981;
    animation: pulseGreen 2.5s infinite;
}
.integrity-seal.tampered .seal-icon {
    color: #ef4444;
    animation: shake 0.5s infinite;
}
/* Nothing was checked, so the seal must not pulse a green all-clear. */
.integrity-seal.muted {
    background: linear-gradient(135deg, rgba(148, 163, 184, 0.08) 0%, rgba(71, 85, 105, 0.08) 100%);
    border-color: rgba(148, 163, 184, 0.3);
}
.integrity-seal.muted .seal-icon {
    color: #94a3b8;
    animation: none;
}
.seal-details h3 {
    margin: 0 0 6px;
    color: #f8fafc;
}
.seal-details p {
    margin: 0;
    font-size: 0.9rem;
    color: #94a3b8;
}
.seal-details code {
    background: rgba(15, 23, 42, 0.6);
    color: #6ee7b7;
    padding: 3px 8px;
    border-radius: 6px;
    font-family: 'Fira Code', monospace;
    font-size: 0.85rem;
    word-break: break-all;
}
.integrity-seal.tampered .seal-details code {
    color: #fca5a5;
}

@keyframes pulseGreen {
    0%, 100% { transform: scale(1); opacity: 1; }
    50% { transform: scale(1.05); opacity: 0.8; }
}
@keyframes shake {
    0%, 100% { transform: rotate(0); }
    20%, 60% { transform: rotate(-5deg); }
    40%, 80% { transform: rotate(5deg); }
}

/* Tables & Lists */
table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 10px;
}
th {
    text-align: left;
    padding: 14px 16px;
    font-size: 0.85rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #94a3b8;
    border-bottom: 2px solid rgba(255, 255, 255, 0.06);
}
td {
    padding: 14px 16px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.04);
    font-size: 0.95rem;
    color: #cbd5e1;
    vertical-align: middle;
}
tr:hover td {
    background: rgba(255, 255, 255, 0.01);
}
.artifact-link {
    color: #a5b4fc;
    text-decoration: underline;
    text-decoration-color: rgba(165, 180, 252, 0.45);
    text-underline-offset: 3px;
}
.artifact-link:hover {
    color: #ffffff;
    text-decoration-color: currentColor;
}
.artifact-link:focus-visible {
    outline: 2px solid #a5b4fc;
    outline-offset: 3px;
    border-radius: 4px;
}
tr[id^="artifact-detail-"], .finding-detail {
    scroll-margin-top: 24px;
}
.artifact-desc {
    margin-top: 3px;
    font-size: 0.78rem;
    color: #64748b;
    font-style: italic;
    max-width: 360px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
}
[data-theme="light"] .artifact-desc {
    color: #64748b;
}


/* Expandable artifact record rows (Evidence Inventory full record) */
.row-toggle {
    background: transparent;
    border: none;
    color: #a5b4fc;
    cursor: pointer;
    font-size: 0.8rem;
    line-height: 1;
    padding: 0 4px 0 0;
    vertical-align: middle;
}
.row-toggle:hover {
    color: #ffffff;
}
.artifact-detail-row td {
    background: rgba(165, 180, 252, 0.04);
    padding: 12px 16px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.04);
}
.artifact-record {
    display: flex;
    flex-direction: column;
    gap: 10px;
}
.record-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 10px 24px;
}
.record-field {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
    font-size: 0.85rem;
    color: #cbd5e1;
}
.record-field-full {
    grid-column: 1 / -1;
}
.record-label {
    font-size: 0.7rem;
    letter-spacing: 0.05em;
    text-transform: uppercase;
    color: #64748b;
}
.record-link {
    color: #a5b4fc;
    text-decoration: underline;
    text-underline-offset: 2px;
}
.record-link:hover {
    color: #ffffff;
}
.record-hash,
.record-meta {
    word-break: break-all;
    font-size: 0.8rem;
    color: #94a3b8;
}
.record-meta {
    max-height: 120px;
    overflow-y: auto;
}
[data-theme="light"] .artifact-detail-row td {
    background: rgba(99, 102, 241, 0.05);
}


/* Frida Live Terminal Visualizer */
.terminal-block {
    background: #090d16;
    border: 1px solid #1e293b;
    border-radius: 16px;
    padding: 24px;
    font-family: 'Fira Code', 'Courier New', Courier, monospace;
    font-size: 0.9rem;
    color: #10b981;
    box-shadow: inset 0 0 20px rgba(0,0,0,0.8);
    position: relative;
    max-height: 480px;
    overflow-y: auto;
}
.terminal-block::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0; bottom: 0;
    background: linear-gradient(rgba(18, 16, 16, 0) 50%, rgba(0, 0, 0, 0.25) 50%), linear-gradient(90deg, rgba(255, 0, 0, 0.06), rgba(0, 255, 0, 0.02), rgba(0, 0, 255, 0.06));
    background-size: 100% 4px, 6px 100%;
    pointer-events: none;
}
.terminal-line {
    margin-bottom: 6px;
    line-height: 1.4;
    white-space: pre-wrap;
    word-break: break-all;
}
.terminal-line.info { color: #38bdf8; }
.terminal-line.warn { color: #fbbf24; }
.terminal-line.error { color: #f87171; }
.terminal-line.success { color: #34d399; }

/* Frida Session Replay + Network Traffic Analysis */
.session-card,
.traffic-card {
    background: rgba(30, 41, 59, 0.35);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 16px;
    padding: 20px;
    margin-bottom: 18px;
}
.session-header,
.traffic-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 14px;
    flex-wrap: wrap;
}
.session-id {
    font-family: 'Fira Code', 'Courier New', Courier, monospace;
    color: #e2e8f0;
    font-size: 1.05rem;
    font-weight: 600;
}
.session-name {
    color: #94a3b8;
    margin-left: 8px;
}
.session-meta-grid,
.traffic-meta-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 8px 16px;
    margin-bottom: 14px;
}
.session-meta-item,
.traffic-meta-item {
    display: flex;
    flex-direction: column;
    gap: 2px;
}
.session-meta-item .k,
.traffic-meta-item .k {
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #64748b;
}
.session-meta-item .v,
.traffic-meta-item .v {
    font-size: 0.9rem;
    color: #cbd5e1;
    word-break: break-all;
}
.traffic-subhead {
    font-size: 0.8rem;
    color: #cbd5e1;
    margin-bottom: 6px;
}
.method-badge {
    font-family: 'Fira Code', 'Courier New', Courier, monospace;
    font-size: 0.75rem;
    background: rgba(99, 102, 241, 0.12);
    color: #a5b4fc;
    border: 1px solid rgba(99, 102, 241, 0.25);
    border-radius: 999px;
    padding: 2px 8px;
    white-space: nowrap;
}
.url-cell {
    font-family: 'Fira Code', 'Courier New', Courier, monospace;
    font-size: 0.82rem;
    color: #38bdf8;
    word-break: break-all;
}
.traffic-two-col {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 18px;
}
.hook-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 14px;
}
.hook-chip {
    font-family: 'Fira Code', 'Courier New', Courier, monospace;
    font-size: 0.78rem;
    background: rgba(99, 102, 241, 0.12);
    color: #a5b4fc;
    border: 1px solid rgba(99, 102, 241, 0.25);
    border-radius: 999px;
    padding: 3px 10px;
}
.hook-chip.more {
    background: transparent;
    color: #64748b;
    border-style: dashed;
}
.script-list {
    margin: 0 0 14px 0;
    padding-left: 18px;
    color: #cbd5e1;
    font-size: 0.88rem;
}
.script-list li {
    margin-bottom: 4px;
}
.script-list code {
    color: #38bdf8;
    font-family: 'Fira Code', 'Courier New', Courier, monospace;
}
.session-subhead {
    font-size: 0.8rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #64748b;
    margin: 14px 0 8px;
}
[data-theme="light"] .session-card,
[data-theme="light"] .traffic-card {
    background: rgba(99, 102, 241, 0.05);
    border-color: rgba(99, 102, 241, 0.15);
}
[data-theme="light"] .hook-chip {
    background: rgba(99, 102, 241, 0.08);
}
.table-wrap {
    overflow-x: auto;
    margin-bottom: 6px;
}
.table-wrap table {
    min-width: 560px;
}

/* Comparison View */
.comparison-banner {
    margin-top: 18px;
    padding: 14px 18px;
    border: 1px solid rgba(99, 102, 241, 0.3);
    background: rgba(99, 102, 241, 0.08);
    border-radius: 14px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
}
.comparison-banner-cases {
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: 700;
}
.comparison-case {
    color: #f8fafc;
    font-size: 1rem;
}
.comparison-vs {
    color: #a5b4fc;
    font-size: 0.8rem;
    text-transform: uppercase;
    letter-spacing: 0.1em;
}
.comparison-mode-toggle {
    display: inline-flex;
    border: 1px solid rgba(148, 163, 184, 0.3);
    border-radius: 9999px;
    overflow: hidden;
}
.compare-mode-btn {
    background: transparent;
    color: #cbd5e1;
    border: none;
    padding: 6px 14px;
    font-size: 0.78rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    cursor: pointer;
}
.compare-mode-btn.active {
    background: rgba(99, 102, 241, 0.25);
    color: #f8fafc;
}
.compare-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 14px;
}
.compare-metrics-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 14px;
}
.compare-side {
    background: rgba(148, 163, 184, 0.05);
    border: 1px solid rgba(148, 163, 184, 0.15);
    border-radius: 12px;
    padding: 12px 14px;
}
.compare-side h4 {
    margin: 0 0 10px;
    font-size: 0.85rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #94a3b8;
}
.compare-metric-list {
    margin: 0;
    display: flex;
    flex-direction: column;
    gap: 6px;
}
.compare-metric {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 10px;
    font-size: 0.85rem;
}
.compare-metric dt {
    color: #94a3b8;
}
.compare-metric dd {
    margin: 0;
    font-weight: 700;
    color: #f8fafc;
}
.compare-delta.changed {
    color: #fde047;
}
.compare-delta.same {
    color: #6ee7b7;
}
.compare-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.85rem;
}
.compare-table th {
    text-align: left;
    padding: 8px 10px;
    color: #94a3b8;
    font-size: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    border-bottom: 1px solid rgba(148, 163, 184, 0.2);
}
.compare-table td {
    padding: 8px 10px;
    border-bottom: 1px solid rgba(148, 163, 184, 0.12);
    vertical-align: top;
}
.compare-row.same td { background: rgba(16, 185, 129, 0.04); }
.compare-row.changed td { background: rgba(245, 158, 11, 0.06); }
.compare-row.left-only td, .compare-row.right-only td { background: rgba(239, 68, 68, 0.06); }
.compare-status-same { background: rgba(16, 185, 129, 0.15); color: #6ee7b7; border-color: rgba(16, 185, 129, 0.3); }
.compare-status-changed { background: rgba(245, 158, 11, 0.15); color: #fde047; border-color: rgba(245, 158, 11, 0.3); }
.compare-status-left-only, .compare-status-right-only { background: rgba(239, 68, 68, 0.15); color: #fca5a5; border-color: rgba(239, 68, 68, 0.3); }
.change-chip {
    display: inline-block;
    background: rgba(245, 158, 11, 0.12);
    color: #fde047;
    border: 1px solid rgba(245, 158, 11, 0.3);
    border-radius: 9999px;
    padding: 1px 8px;
    font-size: 0.72rem;
    margin: 1px 4px 1px 0;
}
.two-col {
    grid-template-columns: 1fr 1fr;
}
[data-theme="light"] .comparison-case { color: #1e293b; }
[data-theme="light"] .compare-mode-btn.active { color: #1e293b; }
[data-theme="light"] .compare-metric dd { color: #1e293b; }
[data-theme="light"] .compare-side { background: rgba(99, 102, 241, 0.04); }

/* Collapsible Threat Intel Panels */
.threat-panel {
    background: rgba(30, 41, 59, 0.3);
    border: 1px solid rgba(255, 255, 255, 0.05);
    border-radius: 16px;
    margin-bottom: 12px;
    overflow: hidden;
}
.threat-header {
    padding: 16px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    cursor: pointer;
    background: rgba(30, 41, 59, 0.5);
    transition: background 0.2s ease;
}
.threat-header:hover {
    background: rgba(30, 41, 59, 0.8);
}
.threat-title {
    display: flex;
    align-items: center;
    gap: 12px;
    font-weight: 600;
    color: #f8fafc;
}
.threat-arrow {
    transition: transform 0.2s ease;
    font-size: 0.8rem;
    color: #94a3b8;
}
.threat-body {
    padding: 0;
    max-height: 0;
    overflow: hidden;
    transition: all 0.3s cubic-bezier(0, 1, 0, 1);
    background: rgba(15, 23, 42, 0.4);
}
.threat-panel.expanded .threat-body {
    padding: 20px;
    max-height: 1000px;
    transition: all 0.3s cubic-bezier(1, 0, 1, 0);
}
.threat-panel.expanded .threat-arrow {
    transform: rotate(90deg);
}

pre {
    background: rgba(15, 23, 42, 0.85);
    border: 1px solid rgba(255, 255, 255, 0.05);
    padding: 16px;
    border-radius: 12px;
    font-family: 'Fira Code', monospace;
    font-size: 0.85rem;
    color: #e2e8f0;
    overflow-x: auto;
    margin: 8px 0;
}
code {
    font-family: 'Fira Code', monospace;
}
.section {
    background: rgba(30, 41, 59, 0.25);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 20px;
    padding: 30px;
    margin-bottom: 30px;
}
ul { margin: 8px 0 0 18px; } p { color: #cbd5e1; }

/* Metrics Grid */
.metrics-grid .card.metric {
    flex-direction: row;
    flex-wrap: wrap;
    align-items: center;
    text-align: left;
    padding: 20px;
}
.metrics-grid .card.metric h3 {
    margin-bottom: 12px;
}
.metrics-grid .metric-row {
    display: flex;
    flex-wrap: wrap;
    gap: 24px;
}
.metrics-grid .metric-item {
    display: flex;
    align-items: baseline;
    gap: 6px;
    font-size: 0.95rem;
    color: #cbd5e1;
}
.metrics-grid .metric-item .metric-val {
    font-weight: 700;
    color: #f8fafc;
}
.metrics-grid .metric-sub {
    display: block;
    font-size: 0.65rem;
    color: #475569;
    margin-top: 4px;
    text-transform: uppercase;
    letter-spacing: 0.06em;
}

/* Buttons */
.btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 10px 18px;
    background: #6366f1;
    color: #fff;
    border: none;
    border-radius: 8px;
    font-size: 0.9rem;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.2s;
}
.btn:hover {
    background: #4f46e5;
    transform: translateY(-1px);
}
.btn:disabled {
    background: #475569;
    cursor: not-allowed;
    opacity: 0.7;
}
.spinner {
    width: 14px;
    height: 14px;
    border: 2px solid rgba(255,255,255,0.3);
    border-radius: 50%;
    border-top-color: #fff;
    animation: spin 0.8s linear infinite;
}
@keyframes spin {
    to { transform: rotate(360deg); }
}

/* Toasts */
.toast {
    position: fixed;
    bottom: 30px;
    right: 30px;
    padding: 14px 20px;
    background: rgba(15, 23, 42, 0.95);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 10px;
    color: #f8fafc;
    font-size: 0.9rem;
    display: flex;
    align-items: center;
    gap: 8px;
    box-shadow: 0 10px 30px rgba(0,0,0,0.4);
    animation: slideIn 0.3s ease;
    z-index: 1000;
}

/* Section Annotations */
.annotation-btn {
    position: absolute;
    top: 14px;
    right: 14px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 30px;
    height: 30px;
    padding: 0;
    background: rgba(99, 102, 241, 0.12);
    color: #a5b4fc;
    border: 1px solid rgba(99, 102, 241, 0.35);
    border-radius: 8px;
    cursor: pointer;
    font-size: 0.85rem;
    line-height: 1;
    transition: all 0.2s;
}
.annotation-btn:hover {
    background: rgba(99, 102, 241, 0.25);
    color: #e0e7ff;
}
.annotation-btn.has-note {
    background: rgba(99, 102, 241, 0.25);
    border-color: #6366f1;
    color: #e0e7ff;
}
.annotation-note {
    margin: 12px 0 0;
    padding: 12px 14px;
    background: rgba(99, 102, 241, 0.08);
    border-left: 3px solid #6366f1;
    border-radius: 0 10px 10px 0;
    font-size: 0.9rem;
    white-space: pre-wrap;
    word-break: break-word;
}
.annotation-note-meta {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-top: 8px;
    font-size: 0.78rem;
    color: #94a3b8;
}
.annotation-note-actions {
    margin-left: auto;
    display: inline-flex;
    gap: 8px;
}
.annotation-note-actions button {
    background: none;
    border: none;
    color: #a5b4fc;
    font-size: 0.78rem;
    cursor: pointer;
    padding: 0;
    text-decoration: underline;
}
.annotation-note-actions button:hover {
    color: #e0e7ff;
}
.annotation-popover {
    position: absolute;
    top: 48px;
    right: 14px;
    z-index: 50;
    width: min(340px, calc(100% - 28px));
    padding: 14px;
    background: #1e293b;
    border: 1px solid rgba(99, 102, 241, 0.4);
    border-radius: 12px;
    box-shadow: 0 12px 40px rgba(0,0,0,0.5);
}
.annotation-popover[hidden] {
    display: none;
}
.annotation-popover-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 0.85rem;
    font-weight: 600;
    margin-bottom: 8px;
    color: #e2e8f0;
}
.annotation-popover-close {
    background: none;
    border: none;
    color: #94a3b8;
    font-size: 1rem;
    cursor: pointer;
    padding: 0 2px;
    line-height: 1;
}
.annotation-popover-close:hover {
    color: #f8fafc;
}
.annotation-input {
    width: 100%;
    box-sizing: border-box;
    min-height: 90px;
    padding: 10px;
    background: rgba(15, 23, 42, 0.7);
    color: #f1f5f9;
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 8px;
    font-family: inherit;
    font-size: 0.9rem;
    resize: vertical;
}
.annotation-input:focus {
    outline: none;
    border-color: #6366f1;
}
.annotation-popover-actions {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-top: 10px;
}
.annotation-save {
    padding: 6px 14px;
    background: #6366f1;
    color: #fff;
    border: none;
    border-radius: 8px;
    font-size: 0.82rem;
    font-weight: 600;
    cursor: pointer;
}
.annotation-save:hover {
    background: #4f46e5;
}
.annotation-cancel, .annotation-delete {
    padding: 6px 10px;
    background: transparent;
    color: #cbd5e1;
    border: 1px solid rgba(255, 255, 255, 0.2);
    border-radius: 8px;
    font-size: 0.82rem;
    cursor: pointer;
}
.annotation-cancel:hover {
    border-color: #94a3b8;
}
.annotation-delete {
    margin-left: auto;
    color: #fca5a5;
    border-color: rgba(248, 113, 113, 0.4);
}
.annotation-delete:hover {
    background: rgba(248, 113, 113, 0.12);
}

/* AI-Generated Executive Summary */
.ai-summary-hint {
    font-size: 0.85rem;
    color: #94a3b8;
    margin-bottom: 14px;
}
.ai-summary-status {
    font-size: 0.85rem;
    color: #94a3b8;
    padding: 10px 14px;
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.04);
    border: 1px dashed rgba(255, 255, 255, 0.12);
    margin-bottom: 14px;
}
.ai-summary-status.busy {
    color: #a5b4fc;
    border-color: #6366f1;
    background: rgba(99, 102, 241, 0.08);
}
.ai-summary-status.ok {
    color: #6ee7b7;
    border-color: #10b981;
    background: rgba(16, 185, 129, 0.08);
}
.ai-summary-status.error {
    color: #fca5a5;
    border-color: #ef4444;
    background: rgba(239, 68, 68, 0.08);
}
.ai-summary-output {
    margin-bottom: 14px;
    padding: 14px 16px;
    border-left: 3px solid #6366f1;
    background: rgba(99, 102, 241, 0.06);
    border-radius: 0 10px 10px 0;
    font-size: 0.95rem;
    line-height: 1.6;
}
.ai-summary-output p {
    margin: 0 0 10px;
}
.ai-summary-output p:last-child {
    margin-bottom: 0;
}
.ai-summary-output ul {
    margin: 0 0 10px;
    padding-left: 20px;
}
.ai-summary-output ul:last-child {
    margin-bottom: 0;
}
.ai-summary-actions {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
}
.btn-ai-regenerate {
    background: #0ea5e9;
}
.btn-ai-settings {
    background: transparent;
    border: 1px solid rgba(255, 255, 255, 0.2);
    color: #e2e8f0;
}
.btn-ai-cancel {
    background: #475569;
}
.ai-dialog-backdrop {
    position: fixed;
    inset: 0;
    z-index: 1000;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgba(2, 6, 23, 0.7);
    backdrop-filter: blur(4px);
    padding: 20px;
}
.ai-dialog-backdrop[hidden] {
    display: none !important;
}
.ai-dialog {
    background: #1e293b;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 16px;
    padding: 22px;
    width: 100%;
    max-width: 460px;
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.5);
}
.ai-dialog-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;
}
.ai-dialog-head h3 {
    margin: 0;
    font-size: 1.05rem;
}
.ai-dialog-note {
    font-size: 0.8rem;
    color: #94a3b8;
    margin: 0 0 14px;
}
.ai-dialog-note code {
    color: #a5b4fc;
}
.ai-dialog-field {
    display: block;
    margin-bottom: 12px;
}
.ai-dialog-field span {
    display: block;
    font-size: 0.8rem;
    color: #cbd5e1;
    margin-bottom: 4px;
}
.ai-dialog-field input {
    width: 100%;
    padding: 9px 12px;
    border-radius: 8px;
    border: 1px solid rgba(255, 255, 255, 0.15);
    background: rgba(15, 23, 42, 0.6);
    color: #e2e8f0;
    font-size: 0.9rem;
    box-sizing: border-box;
}
.ai-dialog-field input:focus {
    outline: none;
    border-color: #6366f1;
}
.ai-dialog-actions {
    display: flex;
    gap: 10px;
    justify-content: flex-end;
    margin-top: 16px;
}

    .toast-icon {
        font-size: 1.1rem;
        font-weight: bold;
    }

    @keyframes slideIn {
        from { transform: translateY(20px); opacity: 0; }
        to { transform: translateY(0); opacity: 1; }
    }

    /* Metrics Grid */
    .metrics-grid .card.metric {
        flex-direction: row;
        flex-wrap: wrap;
        align-items: center;
        text-align: left;
        padding: 20px;
    }
    .metrics-grid .card.metric h3 {
        margin-bottom: 12px;
    }
    .metrics-grid .metric-row {
        display: flex;
        flex-wrap: wrap;
        gap: 24px;
    }
    .metrics-grid .metric-item {
        display: flex;
        align-items: baseline;
        gap: 6px;
        font-size: 0.95rem;
        color: #cbd5e1;
    }
    .metrics-grid .metric-item .metric-val {
        font-weight: 700;
        color: #f8fafc;
    }
    .metrics-grid .metric-sub {
        display: block;
        font-size: 0.65rem;
        color: #475569;
        margin-top: 4px;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }

    /* Buttons */
    .btn {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 10px 18px;
        background: #6366f1;
        color: #fff;
        border: none;
        border-radius: 8px;
        font-size: 0.9rem;
        font-weight: 600;
        cursor: pointer;
        transition: all 0.2s;
    }
    .btn:hover {
        background: #4f46e5;
        transform: translateY(-1px);
    }
    .btn:disabled {
        background: #475569;
        cursor: not-allowed;
        opacity: 0.7;
    }
    .spinner {
        width: 14px;
        height: 14px;
        border: 2px solid rgba(255,255,255,0.3);
        border-radius: 50%;
        border-top-color: #fff;
        animation: spin 0.8s linear infinite;
    }
    @keyframes spin {
        to { transform: rotate(360deg); }
    }

    /* Toasts */
    .toast {
        position: fixed;
        bottom: 30px;
        right: 30px;
        padding: 14px 20px;
        background: rgba(15, 23, 42, 0.95);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 10px;
        color: #f8fafc;
        font-size: 0.9rem;
        display: flex;
        align-items: center;
        gap: 8px;
        box-shadow: 0 10px 30px rgba(0,0,0,0.4);
        animation: slideIn 0.3s ease;
        z-index: 1000;
    }
    .toast-icon {
        font-size: 1.1rem;
        font-weight: bold;
    }
    @keyframes slideIn {
        from { transform: translateY(20px); opacity: 0; }
        to { transform: translateY(0); opacity: 1; }
    }

    /* Theme Toggle */
    .theme-toggle {
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 1000;
        background: var(--bg-surface);
        border: 1px solid var(--border-color);
        border-radius: 50%;
        width: 44px;
        height: 44px;
        display: flex;
        align-items: center;
        justify-content: center;
        cursor: pointer;
        transition: all 0.2s;
        color: var(--text-primary);
    }
    .theme-toggle:hover {
        background: var(--bg-elevated);
        transform: scale(1.05);
    }
    .theme-toggle svg {
        width: 20px;
        height: 20px;
    }

    /* CSS Variables */
    :root {
        --bg-gradient: radial-gradient(circle at top right, #1e1b4b 0%, #0f172a 100%);
        --bg-base: #0f172a;
        --bg-surface: rgba(30, 41, 59, 0.5);
        --bg-elevated: rgba(30, 41, 59, 0.45);
        --text-primary: #f8fafc;
        --text-secondary: #94a3b8;
        --text-muted: #64748b;
        --border-color: rgba(255, 255, 255, 0.08);
        --accent: #6366f1;
        --success: #10b981;
        --warning: #f59e0b;
        --error: #ef4444;
        --metric-row: flex;
        --metric-wrap: wrap;
        --metric-gap: 24px;
    }

    [data-theme="light"] {
        --bg-gradient: radial-gradient(circle at top right, #e2e8f0 0%, #f8fafc 100%);
        --bg-base: #f8fafc;
        --bg-surface: rgba(255, 255, 255, 0.8);
        --bg-elevated: rgba(255, 255, 255, 0.95);
        --text-primary: #1e293b;
        --text-secondary: #475569;
        --text-muted: #94a3b8;
        --border-color: rgba(0, 0, 0, 0.08);
        --accent: #4f46e5;
        --success: #059669;
        --warning: #d97706;
        --error: #dc2626;
    }

    /* Theme-aware overrides for the original report palette. */
    body {
        color: var(--text-primary);
        background: var(--bg-gradient);
    }
    .hero, .card, .tabs-nav {
        background: var(--bg-surface);
        border-color: var(--border-color);
    }
    h1, h2, h3, h4, .metric .val, .threat-title {
        color: var(--text-primary);
    }
    .hero p, p, td {
        color: var(--text-secondary);
    }
    th, .metric h3, .muted {
        color: var(--text-muted);
    }
    .tab-btn {
        color: var(--text-secondary);
    }
    .tab-btn.active, .btn {
        background: var(--accent);
    }
    .theme-toggle {
        background: var(--bg-surface);
        border-color: var(--border-color);
        color: var(--text-primary);
    }

    /* Category breakdown horizontal bar chart. */
    .category-bars {
        display: flex;
        flex-direction: column;
        gap: 10px;
    }
    .category-bar-row {
        display: grid;
        grid-template-columns: 160px 1fr 90px;
        align-items: center;
        gap: 12px;
        font-size: 0.88rem;
    }
    .category-bar-name {
        font-weight: 600;
        color: var(--text-primary);
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .category-bar-track {
        background: rgba(148, 163, 184, 0.15);
        border-radius: 4px;
        height: 14px;
        overflow: hidden;
    }
    .category-bar-fill {
        height: 100%;
        border-radius: 4px;
    }
    .category-bar-count {
        text-align: right;
        color: var(--text-muted);
        font-variant-numeric: tabular-nums;
    }

    /* Severity distribution donut chart. */
    .donut-layout {
        display: flex;
        align-items: center;
        gap: 24px;
        flex-wrap: wrap;
    }
    .donut-chart {
        width: 160px;
        height: 160px;
        flex: 0 0 auto;
    }
    .donut-center-label {
        fill: var(--text-primary);
        font-size: 28px;
        font-weight: 700;
        text-anchor: middle;
    }
    .donut-center-sub {
        fill: var(--text-muted);
        font-size: 11px;
        text-anchor: middle;
        text-transform: uppercase;
        letter-spacing: 0.08em;
    }
    .donut-segment {
        transition: opacity 0.15s ease;
        cursor: default;
    }
    .donut-segment:hover,
    .donut-segment:focus-visible {
        opacity: 0.8;
        outline: none;
    }
    .donut-legend {
        display: flex;
        flex-direction: column;
        gap: 8px;
        min-width: 180px;
    }
    .donut-legend-item {
        display: flex;
        align-items: center;
        gap: 10px;
        font-size: 0.88rem;
    }
    .donut-legend-swatch {
        width: 12px;
        height: 12px;
        border-radius: 3px;
        flex: 0 0 auto;
    }
    .donut-legend-count {
        margin-left: auto;
        font-weight: 600;
        color: var(--text-primary);
    }

    /* Filterable artifact tables. */
    .table-filter-bar {
        display: flex;
        align-items: center;
        gap: 10px;
        margin: 12px 0;
        flex-wrap: wrap;
    }
    .table-filter-input {
        flex: 1;
        min-width: 220px;
        padding: 8px 12px;
        background: var(--bg-surface);
        color: var(--text-primary);
        border: 1px solid var(--border-color);
        border-radius: 6px;
        font-size: 0.9rem;
    }
    .table-filter-input:focus-visible {
        outline: 2px solid var(--accent);
        outline-offset: 1px;
    }
    .filter-count {
        font-size: 0.8rem;
        color: var(--text-muted);
    }
    .filter-empty {
        margin-top: 8px;
    }
    /* Per-table CSV export buttons. */
    .csv-actions {
        display: flex;
        align-items: center;
        gap: 8px;
        margin: 10px 0 4px;
    }
    .csv-actions .btn-csv {
        padding: 6px 12px;
        font-size: 0.82rem;
    }
    .btn-csv {
        background: var(--bg-surface);
        color: var(--text-primary);
        border: 1px solid var(--border-color);
        border-radius: 6px;
        cursor: pointer;
    }
    .btn-csv:hover {
        border-color: var(--accent);
        color: var(--accent);
    }
    .btn-csv:focus-visible {
        outline: 2px solid var(--accent);
        outline-offset: 1px;
    }
    .csv-actions[hidden] {
        display: none;
    }
    .report-stamp {
        margin-top: 10px;
        font-size: 0.78rem;
        color: var(--text-muted);
    }
    .report-stamp code {
        font-size: 0.75rem;
        cursor: help;
    }
    .sha256-cell {
        font-size: 0.78rem;
        letter-spacing: 0.03em;
        word-break: break-all;
        cursor: help;
    }

    /* Browser print / Save as PDF output. */
    @media print {
        @page { margin: 14mm; }
        body {
            background: #fff !important;
            color: #111827 !important;
            -webkit-print-color-adjust: exact;
            print-color-adjust: exact;
        }
        .page { max-width: none; padding: 0; }
        .theme-toggle, .tabs-nav, .report-actions, .toast { display: none !important; }
        .annotation-btn, .annotation-popover { display: none !important; }
        .ai-summary-actions, .ai-dialog-backdrop { display: none !important; }
        .table-filter-bar { display: none !important; }
        .filter-empty { display: none !important; }
        .csv-actions { display: none !important; }
        tr[hidden] { display: none !important; }
        .tab-content {
            display: block !important;
            animation: none !important;
            break-inside: avoid;
            page-break-inside: avoid;
        }
        .tab-content + .tab-content { break-before: page; page-break-before: always; }
        .card, .hero, .integrity-seal { box-shadow: none !important; }
        .card:hover { transform: none; }
        .threat-body { max-height: none !important; padding: 20px !important; }
        .threat-panel { break-inside: avoid; page-break-inside: avoid; }
    }
""".strip()


TEMPLATE_ALIASES = {
    "executive.html": "executive_report.html",
    "technical.html": "technical_report.html",
    "executive": "executive_report.html",
    "technical": "technical_report.html",
}


def render_html_report(template_path: pathlib.Path, context: dict[str, Any]) -> str:
    template_path = _resolve_template_path(template_path)
    env = Environment(
        loader=FileSystemLoader(str(template_path.parent)),
        autoescape=select_autoescape(["html", "xml"]),
        auto_reload=False,
    )
    env.filters["tojson_pretty"] = lambda value: dumps(_json_safe(value), indent=2, sort_keys=True)
    # Jinja's global namespace is documented as accepting arbitrary values, but
    # the type checker narrows ``env.globals`` to the default namespace literal's
    # value types; widen it so template globals stay assignable.
    jinja_globals = cast(MutableMapping[str, Any], env.globals)
    jinja_globals["_METRIC_LABELS"] = _METRIC_LABELS
    jinja_globals["_METRIC_SUB_LABELS"] = _METRIC_SUB_LABELS
    jinja_globals["ARTIFACTS"] = context.get("artifacts", [])
    jinja_globals["EVIDENCE_INVENTORY"] = context.get("evidence_inventory", [])
    jinja_globals["INTEGRITY"] = context.get("integrity", {})
    tmpl = env.get_template(template_path.name)
    return tmpl.render(**_prepare_context(context))


def write_html_report(
    template_path: pathlib.Path, context: dict[str, Any], output_path: pathlib.Path
) -> None:
    html = render_html_report(template_path, context)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")


_METRIC_LABELS = {
    "artifact_row_count": "from action result payload",
    "evidence_item_count": "case evidence inventory",
    "mastg_reference_count": "OWASP MASTG references",
    "integrity_verified_count": "cryptographic verification",
    "total_findings": "total artifacts reported",
    "total_artifact_count": "registered artifacts",
}


def _resolve_template_path(template_path: pathlib.Path) -> pathlib.Path:
    alias = TEMPLATE_ALIASES.get(template_path.name) or TEMPLATE_ALIASES.get(template_path.stem)
    if alias:
        candidate = template_path.with_name(alias)
        if candidate.exists():
            return candidate
    return template_path


def _artifact_anchor(
    value: Any, fallback: int | str = "row", prefix: str = "artifact-detail"
) -> str:
    """Return a stable, HTML-id-safe anchor for an artifact detail row."""
    raw = str(value or "").strip()
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", raw).strip("-")
    safe_prefix = re.sub(r"[^A-Za-z0-9_-]+", "-", prefix).strip("-") or "artifact-detail"
    return f"{safe_prefix}-{slug or fallback}"


def _json_safe(value: Any) -> Any:
    """Return a value that can be embedded safely by Jinja's ``tojson`` filter.

    Report contexts can contain optional values represented by Jinja
    ``Undefined`` objects or runtime values such as ``Path``/enum instances.
    The browser export must remain usable when one optional field is absent;
    normalize those values at the serialization boundary instead of allowing
    one field to abort the complete report.
    """
    if isinstance(value, Undefined):
        return None
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_json_safe(item) for item in value]
    return str(value)


def _prepare_context(context: dict[str, Any]) -> dict[str, Any]:
    prepared = dict(context)
    prepared.setdefault("embedded_css", EMBEDDED_REPORT_CSS)
    prepared.setdefault("artifact_count", 0)
    prepared.setdefault("selected_artifact_count", 0)
    prepared.setdefault("active_jobs", 0)
    prepared.setdefault("runtime_sessions", 0)
    prepared.setdefault("runtime_session_replays", [])
    prepared.setdefault("traffic_analyses", [])
    # ``traffic_analyses`` is the page slice; ``all_traffic_analyses`` is the
    # population the export carries. A caller that predates the split supplies
    # only the slice, which is then the most complete set available.
    prepared.setdefault("all_traffic_analyses", list(prepared.get("traffic_analyses") or []))
    prepared.setdefault("traffic_captures", [])
    prepared.setdefault("traffic_summary", {})
    prepared.setdefault("apk_analyses", [])
    # Flat rows for the APK CSV: every merged package, not the rendered five.
    prepared.setdefault("apk_analysis_rows", [])
    prepared.setdefault("apk_summary", {})
    prepared.setdefault("comparison", None)
    prepared.setdefault("inventory_items", 0)
    prepared.setdefault("payload_data_rows", 0)
    prepared.setdefault("verify_count", 0)
    prepared.setdefault("evidence_item_count", 0)
    prepared.setdefault("total_findings", 0)
    prepared.setdefault("total_artifact_count", 0)
    prepared.setdefault("artifact_row_count", 0)
    prepared.setdefault("mastg_reference_count", 0)
    prepared.setdefault("integrity_verified_count", 0)
    prepared.setdefault("report_sections", prepared.get("report_sections") or [])
    prepared.setdefault("export_buttons", [])
    prepared["severity_segments"] = _severity_distribution(prepared.get("artifacts"))
    prepared["severity_total"] = sum(segment["count"] for segment in prepared["severity_segments"])
    prepared["category_bars"] = _category_distribution(
        prepared.get("artifacts"), prepared.get("evidence_inventory")
    )
    prepared["category_total"] = sum(bar["count"] for bar in prepared["category_bars"])
    prepared["collection_timeline"] = _collection_timeline(
        prepared.get("artifacts"), prepared.get("evidence_inventory")
    )
    prepared["collection_timeline_by_device"] = _collection_timeline(
        prepared.get("artifacts"), prepared.get("evidence_inventory"), group_by="device"
    )
    prepared.update(
        _collection_timeline_summary(
            prepared["collection_timeline"],
            prepared.get("artifacts"),
            prepared.get("evidence_inventory"),
        )
    )
    # Captured before the renderer decorates them: the digest covers the case
    # data and the conclusions written from it, not anchors or display fields
    # (scan F-2). Capturing here is what lets the stamp skip stripping.
    digest_artifacts = prepared.get("artifacts") or []
    digest_inventory = prepared.get("evidence_inventory") or []
    # Computed from the raw inventory (before anchoring caps it for the table)
    # so the dependency tree represents every registered artifact.
    prepared["evidence_chain"] = _evidence_chain(
        prepared.get("evidence_inventory"), prepared.get("integrity")
    )
    # Attach child ids so the report can render each artifact's full record
    # (parents + children) without re-parsing the manifest.
    inventory = prepared.get("evidence_inventory") or []
    children_by_parent: dict[str, list[str]] = {}
    for row in inventory:
        for parent_id in row.get("parent_artifact_ids") or []:
            children_by_parent.setdefault(parent_id, []).append(row["artifact_id"])
    prepared["evidence_inventory"] = [
        {**row, "child_artifact_ids": children_by_parent.get(row.get("artifact_id"), [])}
        for row in inventory
    ]
    prepared["evidence_inventory"] = _anchor_rows(
        prepared.get("evidence_inventory"), "artifact-detail"
    )
    prepared["artifacts"] = _anchor_rows(prepared.get("artifacts"), "finding-detail")
    # Recommendations must be derived from the anchored artifact rows so the
    # per-severity action anchors point at rendered finding detail targets.
    prepared["recommendations"] = _recommendations(
        prepared.get("artifacts"), prepared.get("integrity")
    )
    # Stamped after the conclusions exist, so the digest covers them too (scan
    # F-2). Nothing between here and here reads the hash, and the template only
    # reads it at render time. Every digest input is captured here, before
    # decoration, so the stamp has one rule instead of a snapshot rule for two
    # inputs and an inline strip for the third.
    prepared.update(
        _report_version_stamp(
            prepared,
            artifacts=digest_artifacts,
            inventory=digest_inventory,
            recommendations=_digest_rows(prepared["recommendations"]),
        )
    )
    export_data = prepared.get("report_export_data")
    if export_data is None:
        comparison = prepared.get("comparison")
        export_data = {
            "case_id": prepared.get("case_id"),
            "case_title": prepared.get("case_title") or prepared.get("case_id"),
            "generated_at": prepared.get("generated_at"),
            "artifacts": prepared.get("artifacts") or [],
            "evidence_inventory": prepared.get("evidence_inventory") or [],
            "integrity": prepared.get("integrity") or {},
            "runtime_sessions": prepared.get("runtime_session_replays") or [],
            # The export is the dataset, not the display cap: a CSV or JSON
            # download must describe every analysis the case holds. The traffic
            # list is carried whole; the heavier APK cards stay page-sized for
            # the AI summary and the complete package set travels in the flat
            # ``apk_analysis_rows`` beside them.
            "traffic_analyses": prepared.get("all_traffic_analyses") or [],
            "apk_analyses": prepared.get("apk_analyses") or [],
            "apk_analysis_rows": prepared.get("apk_analysis_rows") or [],
        }
        if comparison and comparison.get("enabled"):
            export_data["comparison"] = comparison
    prepared["report_export_data"] = _json_safe(export_data)
    supplied_preview_rows = prepared.get("artifact_preview_rows")
    if isinstance(supplied_preview_rows, list):
        preview_prefix = "artifact-detail" if prepared["evidence_inventory"] else "finding-detail"
        prepared["artifact_preview_rows"] = _anchor_rows(supplied_preview_rows, preview_prefix)
    else:
        preview_source = prepared["evidence_inventory"]
        if not preview_source:
            preview_source = prepared["artifacts"]
        prepared["artifact_preview_rows"] = _artifact_preview_rows(preview_source)
    case_id = str(prepared.get("case_id") or "report")
    safe_case_id = (
        "".join(char if char.isalnum() or char in "-_" else "_" for char in case_id).strip("_")
        or "report"
    )
    prepared.setdefault("report_export_filename", f"{safe_case_id}_report.json")
    prepared.setdefault("report_export_basename", safe_case_id)
    return prepared


_METRIC_SUB_LABELS = {
    "artifact_row_count": "from action result payload",
    "evidence_item_count": "case evidence inventory",
    "mastg_reference_count": "OWASP MASTG references",
    "integrity_verified_count": "cryptographic verification",
    "total_findings": "total artifacts reported",
    "total_artifact_count": "registered artifacts",
}


def _metric_sub_label(metric: str) -> str:
    return _METRIC_SUB_LABELS.get(metric, "")


def _anchor_rows(rows: Any, prefix: str) -> list[dict[str, Any]]:
    """Add renderer-independent navigation anchors to artifact rows."""
    normalized = _artifact_preview_rows(rows)
    anchored: list[dict[str, Any]] = []
    for index, row in enumerate(normalized, start=1):
        artifact_id = row.get("artifact_id") or row.get("id") or index
        enriched = dict(row)
        enriched["detail_anchor"] = _artifact_anchor(artifact_id, index, prefix)
        _apply_verification_fields(enriched)
        anchored.append(enriched)
    return anchored


def _apply_verification_fields(row: dict[str, Any]) -> None:
    """Attach SHA-256 verification display fields to an artifact row.

    Verification state comes from the row itself when present (integrity
    inventory rows) or from the case integrity report keyed by artifact id.
    Rows gain ``verification_status``, ``verification_class`` (badge style),
    ``sha256_short`` (truncated hash), and ``sha256_title`` (hover detail).
    """
    status = str(row.get("status") or "unknown").lower()
    recorded = row.get("recorded_sha256") or row.get("sha256")
    current = row.get("current_sha256")
    row["verification_status"] = status
    row["verification_class"] = _verification_badge_class(status)
    digest = str(current or recorded or "")
    row["sha256_short"] = f"{digest[:12]}…" if digest else "—"
    row["sha256_title"] = _verification_tooltip(status, recorded, current)


def _verification_badge_class(status: str) -> str:
    """Map an integrity status to the report's severity badge classes."""
    return {
        "verified": "low",
        "modified": "high",
        "missing": "critical",
        "unreadable": "high",
        "unsupported": "medium",
    }.get(status, "info")


_SEVERITY_ORDER = ("critical", "high", "medium", "low", "info")
_SEVERITY_COLORS = {
    "critical": "#dc2626",
    "high": "#ef4444",
    "medium": "#f59e0b",
    "low": "#10b981",
    "info": "#6366f1",
}


_CATEGORY_BAR_COLORS = (
    "#6366f1",
    "#10b981",
    "#f59e0b",
    "#ef4444",
    "#8b5cf6",
    "#14b8a6",
    "#ec4899",
    "#0ea5e9",
)


def _category_distribution(rows: Any, inventory: Any = None) -> list[dict[str, Any]]:
    """Aggregate category counts for the horizontal bar chart.

    Prefers the registered evidence inventory (case-backed reports) and falls
    back to finding rows for standalone reports. Returns bars sorted by count
    descending (name ascending for ties) with percentage widths precomputed.
    """
    counts: dict[str, int] = {}
    for source in (inventory, rows):
        if not isinstance(source, list):
            continue
        for row in source:
            if not isinstance(row, Mapping):
                continue
            category = str(row.get("category") or "unknown")
            counts[category] = counts.get(category, 0) + 1
        if counts:
            break
    total = sum(counts.values())

    bars: list[dict[str, Any]] = []
    for index, (name, count) in enumerate(
        sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ):
        percent = round(count / total * 100, 1) if total else 0.0
        bars.append(
            {
                "name": name,
                "count": count,
                "percent": percent,
                "color": _CATEGORY_BAR_COLORS[index % len(_CATEGORY_BAR_COLORS)],
                "label": f"{name}: {count} ({percent}%)",
            }
        )
    return bars


def _digest_rows(rows: Any) -> list[Any]:
    """Return *rows* without render-only keys, for the report digest."""
    return [
        {key: value for key, value in row.items() if key != "anchors"}
        if isinstance(row, Mapping)
        else row
        for row in rows or []
    ]


def _report_version_stamp(
    context: dict[str, Any],
    *,
    artifacts: Any,
    inventory: Any,
    recommendations: Any,
) -> dict[str, Any]:
    """Build the report audit stamp: version, content hash, and generated-at.

    The content hash is a SHA-256 digest over the stable JSON serialization of
    the report's evidence-bearing data *and* the conclusions written on top of
    it: case id, artifacts, evidence inventory, integrity summary, the report
    sections, the rendered timeline, the job and runtime-session outcomes, and
    the recommendations. Identical inputs always produce the same fingerprint,
    so an examiner can re-run the report and detect any payload drift.

    The conclusions are in the digest because they used to be outside it (scan
    F-2): only the inventory was hashed, so a report whose recommendations or
    sections had been rewritten still carried a matching fingerprint while the
    docstring claimed to cover "the report's evidence-bearing data". A digest
    that skips what the report concludes is a hash of the inputs to a claim, not
    of the claim. Render-only decoration (generated-at, titles, CSS, anchors) is
    still excluded: callers pass the artifact and inventory rows *before*
    anchoring, which is why nothing here has to strip keys afterwards.
    """
    try:
        from dfs import __version__ as report_version
    except ImportError:
        report_version = "unknown"
    case_summary = context.get("case_summary") or {}
    hash_payload = _json_safe(
        {
            "case_id": context.get("case_id"),
            "artifacts": artifacts,
            "evidence_inventory": inventory,
            "integrity": {
                "summary": (context.get("integrity") or {}).get("summary") or {},
                "advisory": (context.get("integrity") or {}).get("advisory"),
            },
            "report_sections": context.get("report_sections") or [],
            "highlights": context.get("highlights") or [],
            "collection_timeline": context.get("collection_timeline") or [],
            "collection_timeline_by_device": context.get("collection_timeline_by_device") or [],
            "recommendations": recommendations,
            "job_outcomes": case_summary.get("jobs") or {},
            "runtime_sessions": case_summary.get("runtime_sessions") or {},
        }
    )
    serialized = dumps(hash_payload, sort_keys=True, separators=(",", ":"))
    content_hash = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
    return {
        "report_version": report_version,
        "report_content_hash": content_hash,
        "report_content_hash_short": f"{content_hash[:16]}…",
    }


_RECOMMENDATION_SEVERITY_ORDER = ("critical", "high", "medium", "low", "info")

_TIMELINE_MAX_GROUPS = 12
_TIMELINE_MAX_ROWS = 60


def _parse_utc_timestamp(value: Any) -> dt.datetime | None:
    """Parse an artifact timestamp into an aware UTC datetime, or None.

    Timestamps arrive as ISO-8601 strings (``_utc_now()`` output), as
    space-separated variants, or as epoch numbers. Naive values are assumed
    to be UTC (that is how they are written). Malformed values are skipped so
    one bad row cannot break the whole timeline.
    """
    if value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            return dt.datetime.fromtimestamp(float(value), tz=dt.UTC)
        except (OverflowError, OSError, ValueError):
            return None
    raw = str(value).strip()
    if not raw:
        return None
    text = raw.replace("Z", "+00:00").replace(" ", "T", 1)
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.UTC)
    return parsed.astimezone(dt.UTC)


def _collection_timeline(
    rows: Any, inventory: Any = None, group_by: str = "category"
) -> list[dict[str, Any]]:
    """Build Gantt-style collection timeline bands.

    Prefers the registered evidence inventory (case-backed reports, whose rows
    carry ``created_at_utc``) and falls back to finding rows. Rows without a
    parseable timestamp are skipped. Each band aggregates one group's rows
    into per-row bars positioned as a percentage across the overall time range
    so the chart renders without client-side JS. Bands are ordered by first
    collection time and capped at ``_TIMELINE_MAX_GROUPS``; per-band bars are
    capped at ``_TIMELINE_MAX_ROWS`` (with the remainder reported in the band
    label) so huge cases stay renderable.

    ``group_by`` selects the banding dimension: ``"category"`` (default)
    groups by artifact category, ``"device"`` groups by ``device_serial``
    with unattributed rows collected into a trailing "unassigned" band.
    """
    source = inventory if isinstance(inventory, list) and inventory else rows
    if not isinstance(source, list):
        return []

    grouped: dict[str, list[tuple[dt.datetime, str | None, str]]] = {}
    for row in source:
        if not isinstance(row, Mapping):
            continue
        parsed = _parse_utc_timestamp(row.get("created_at_utc") or row.get("collected_at_utc"))
        if parsed is None:
            continue
        serial = str(row.get("device_serial") or "") or None
        if group_by == "device":
            key = serial or "unassigned"
        else:
            key = str(row.get("category") or "unknown")
        grouped.setdefault(key, []).append((parsed, serial, str(row.get("category") or "unknown")))

    if not grouped:
        return []
    if group_by == "device" and not any(
        entry[1] is not None for entries in grouped.values() for entry in entries
    ):
        # No row carries a device serial, so a device view would collapse
        # everything into one meaningless "unassigned" band; hide it instead.
        return []

    stamps = [entry[0] for entries in grouped.values() for entry in entries]
    earliest = min(stamps)
    latest = max(stamps)
    span_seconds = max((latest - earliest).total_seconds(), 0.0)

    def _percent(moment: dt.datetime) -> float:
        if span_seconds == 0:
            return 0.0
        return round((moment - earliest).total_seconds() / span_seconds * 100, 1)

    bands: list[dict[str, Any]] = []
    for index, (category, entries) in enumerate(
        sorted(grouped.items(), key=lambda item: min(e[0] for e in item[1]))
    ):
        entries.sort(key=lambda entry: entry[0])
        hidden = max(len(entries) - _TIMELINE_MAX_ROWS, 0)
        visible = entries[:_TIMELINE_MAX_ROWS]
        bars: list[dict[str, Any]] = []
        for moment, serial, row_category in visible:
            left = _percent(moment)
            if group_by == "device":
                title = f"{row_category} · {moment.strftime('%Y-%m-%d %H:%M:%S')} UTC" + (
                    f" · device {serial}" if serial else ""
                )
            else:
                title = f"{category} · {moment.strftime('%Y-%m-%d %H:%M:%S')} UTC" + (
                    f" · device {serial}" if serial else ""
                )
            bars.append(
                {
                    "left": left,
                    "width": 100.0 - left
                    if span_seconds == 0
                    else max(100.0 / max(len(stamps), 1) * 0.6, 0.4),
                    "title": title,
                    "label": moment.strftime("%H:%M:%S"),
                }
            )
        band_label = f"{category}: {len(entries)}"
        if hidden:
            band_label = f"{band_label} (showing {len(visible)})"
        bands.append(
            {
                "category": category,
                "count": len(entries),
                "label": band_label,
                "color": _CATEGORY_BAR_COLORS[index % len(_CATEGORY_BAR_COLORS)],
                "bars": bars,
                "first": min(e[0] for e in entries).strftime("%Y-%m-%d %H:%M:%S"),
                "last": max(e[0] for e in entries).strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
    if group_by == "device" and "unassigned" in grouped:
        unassigned = next((band for band in bands if band["category"] == "unassigned"), None)
        if unassigned is not None:
            bands.remove(unassigned)
            bands.append(unassigned)
    return bands[:_TIMELINE_MAX_GROUPS]


def _collection_timeline_summary(
    bands: list[dict[str, Any]], rows: Any, inventory: Any = None
) -> dict[str, Any]:
    """Derive scalar timeline facts (range, totals) for the template header.

    Kept separate from ``_collection_timeline`` so the band builder stays a
    pure list transform while the header scalars can tolerate empty inputs.
    Device counting uses the same source precedence as the band builder.
    """
    summary: dict[str, Any] = {
        "timeline_total": 0,
        "timeline_range_start": "",
        "timeline_range_end": "",
        "timeline_first": "",
        "timeline_last": "",
        "timeline_device_count": 0,
    }
    if not bands:
        return summary

    source = inventory if isinstance(inventory, list) and inventory else rows
    serials: set[str] = set()
    if isinstance(source, list):
        for row in source:
            if isinstance(row, Mapping) and row.get("device_serial"):
                serials.add(str(row["device_serial"]))

    first = bands[0]["first"]
    last = max(band["last"] for band in bands)
    summary.update(
        {
            "timeline_total": sum(band["count"] for band in bands),
            "timeline_range_start": first,
            "timeline_range_end": last,
            "timeline_first": first,
            "timeline_last": last,
            "timeline_device_count": len(serials),
        }
    )
    return summary


def _recommendations(rows: Any, integrity: Any = None) -> list[dict[str, Any]]:
    """Derive prioritized next-step recommendations from report data.

    Severity-driven actions come first (critical/high/medium thresholds),
    followed by integrity findings (modified/missing artifacts). Each
    recommendation carries a priority class matching the badge palette and
    optional anchors linking back to the specific findings that triggered it.
    """
    recommendations: list[dict[str, Any]] = []
    by_severity: dict[str, list[dict[str, Any]]] = {
        severity: [] for severity in _RECOMMENDATION_SEVERITY_ORDER
    }
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            severity = str(row.get("severity") or "info").lower()
            if severity not in by_severity:
                severity = "info"
            by_severity[severity].append(row)

    def _finding_anchor(row: Mapping[str, Any]) -> str | None:
        anchor = row.get("detail_anchor")
        return str(anchor) if anchor else None

    critical = by_severity["critical"]
    if critical:
        anchors = [item for item in (_finding_anchor(row) for row in critical[:5]) if item]
        recommendations.append(
            {
                "priority": "critical",
                "title": "Immediately triage critical findings",
                "detail": f"{len(critical)} critical finding(s) require immediate escalation and containment before further device interaction.",
                "anchors": anchors,
            }
        )

    high = by_severity["high"]
    if high:
        anchors = [item for item in (_finding_anchor(row) for row in high[:5]) if item]
        recommendations.append(
            {
                "priority": "high",
                "title": "Schedule remediation for high-severity findings",
                "detail": f"{len(high)} high-severity finding(s) should be investigated and remediated during this examination cycle.",
                "anchors": anchors,
            }
        )

    medium = by_severity["medium"]
    if medium:
        anchors = [item for item in (_finding_anchor(row) for row in medium[:5]) if item]
        recommendations.append(
            {
                "priority": "medium",
                "title": "Review medium-severity findings",
                "detail": f"{len(medium)} medium-severity finding(s) merit review to determine whether they affect case conclusions.",
                "anchors": anchors,
            }
        )

    summary = (integrity or {}).get("summary") or {} if isinstance(integrity, Mapping) else {}
    modified = int(summary.get("modified_count") or 0)
    missing = int(summary.get("missing_count") or 0)
    if modified:
        recommendations.append(
            {
                "priority": "high",
                "title": "Investigate modified evidence artifacts",
                "detail": f"{modified} artifact(s) no longer match their registered SHA-256. Preserve originals and investigate drift before relying on derived conclusions.",
                "anchors": [],
            }
        )
    if missing:
        recommendations.append(
            {
                "priority": "high",
                "title": "Recover missing evidence artifacts",
                "detail": f"{missing} artifact(s) are absent from the case workspace. The case is incomplete; restore from custody records or re-collect.",
                "anchors": [],
            }
        )

    if not recommendations and (by_severity["low"] or by_severity["info"]):
        low_count = len(by_severity["low"])
        info_count = len(by_severity["info"])
        recommendations.append(
            {
                "priority": "low",
                "title": "Record routine findings in the case notes",
                "detail": f"No critical/high/medium findings. {low_count} low and {info_count} informational finding(s) can be noted for context.",
                "anchors": [],
            }
        )
    return recommendations


def _severity_distribution(rows: Any) -> list[dict[str, Any]]:
    """Aggregate severity counts over artifact/finding rows for the donut chart.

    Returns segments in fixed severity order (critical first), each with the
    badge-matching color, count, percentage, and SVG donut arc geometry.
    """
    counts = dict.fromkeys(_SEVERITY_ORDER, 0)
    if isinstance(rows, list):
        for row in rows:
            if not isinstance(row, Mapping):
                continue
            severity = str(row.get("severity") or row.get("status") or "info").lower()
            if severity not in counts:
                severity = "info"
            counts[severity] += 1
    total = sum(counts.values())

    segments: list[dict[str, Any]] = []
    offset = 0.0
    radius = 60.0
    circumference = 2 * 3.141592653589793 * radius
    for severity in _SEVERITY_ORDER:
        count = counts[severity]
        if count == 0:
            continue
        fraction = count / total
        dash = fraction * circumference
        segments.append(
            {
                "severity": severity,
                "count": count,
                "percent": round(fraction * 100, 1),
                "color": _SEVERITY_COLORS[severity],
                "dash": round(dash, 2),
                "gap": round(circumference - dash, 2),
                "offset": round(-offset, 2),
                "label": f"{severity}: {count} ({round(fraction * 100, 1)}%)",
            }
        )
        offset += dash
    return segments


def _verification_tooltip(status: str, recorded: Any, current: Any) -> str:
    """Build the hover detail text for a SHA-256 verification badge."""
    messages = {
        "verified": "SHA-256 matches the hash recorded at registration.",
        "modified": "SHA-256 differs from the hash recorded at registration.",
        "missing": "File is absent from the case workspace.",
        "unreadable": "File could not be read for hash verification.",
        "unsupported": "Path is not a regular file; hash verification skipped.",
        "unknown": "No verification record for this artifact.",
    }
    detail = messages.get(status, messages["unknown"])
    if status == "modified" and recorded and current:
        detail += f" Recorded {str(recorded)[:16]}… vs current {str(current)[:16]}…"
    return detail


def _artifact_preview_rows(artifacts: Any) -> list[dict[str, Any]]:
    """Return rows for the report preview, preferring registered artifacts."""
    if isinstance(artifacts, list):
        return [row for row in artifacts[:25] if isinstance(row, dict)]
    if isinstance(artifacts, dict):
        return [artifacts]
    return [{"value": artifacts}] if artifacts is not None else []


_CHAIN_MAX_NODES = 60
_CHAIN_NODE_W = 210
_CHAIN_NODE_H = 58
_CHAIN_H_GAP = 48
_CHAIN_V_GAP = 28
_CHAIN_PAD = 20
_CHAIN_CUSTODY_COLOR = "#fbbf24"
_CHAIN_STATUS_COLORS = {
    "verified": "#10b981",
    "modified": "#ef4444",
    "missing": "#f59e0b",
    "unreadable": "#ef4444",
    "unsupported": "#f59e0b",
    "external": "#f59e0b",
    "unknown": "#64748b",
}


def _truncate(value: str, limit: int) -> str:
    """Truncate a display string with an ellipsis, keeping the ending intact."""
    return value if len(value) <= limit else f"{value[: limit - 1]}…"


def _evidence_chain(inventory: Any, integrity: Any = None) -> dict[str, Any]:
    """Build the artifact dependency tree plus the custody chain path.

    Nodes are evidence-inventory artifacts connected by ``parent_artifact_ids``
    edges. Each node is placed at the depth of its longest dependency path from
    the graph roots; within a layer, nodes are ordered by collection time so
    the tree has a stable vertical layout. All geometry (node coordinates,
    elbow edge paths) is precomputed here so the tree renders as static SVG
    without client-side JS — consistent with the report's other
    visualizations and safe for desktop/PDF export.

    The custody chain is the registration-order sequence that feeds the
    chain-of-custody hash entries. Dependency edges whose endpoints are
    *consecutive* on that sequence are flagged as custody links and rendered
    highlighted, showing where the chain of custody runs along dependency
    edges. The full ordered chain is also returned for a path summary row.

    The graph is capped at ``_CHAIN_MAX_NODES`` (with the remainder reported
    in ``hidden_count``) so huge cases stay renderable.
    """
    empty: dict[str, Any] = {
        "empty": True,
        "nodes": [],
        "edges": [],
        "width": 0,
        "height": 0,
        "node_count": 0,
        "edge_count": 0,
        "custody_edge_count": 0,
        "hidden_count": 0,
        "hidden_parent_edges": 0,
        "chain_path": [],
        "chain_status": "unknown",
        "record_status": "unknown",
        "chain_head_short": "",
    }
    if not isinstance(inventory, list):
        return empty
    rows = [row for row in inventory if isinstance(row, Mapping) and row.get("artifact_id")]
    if not rows:
        return empty

    nodes: dict[str, dict[str, Any]] = {}
    for index, row in enumerate(rows, start=1):
        aid = str(row.get("artifact_id") or "").strip()
        if not aid or aid in nodes:
            continue
        path = str(row.get("path") or aid).replace("\\", "/")
        status = str(row.get("status") or "unknown").lower()
        nodes[aid] = {
            "id": aid,
            "label": _truncate(path.rsplit("/", 1)[-1] or aid, 26),
            "category": str(row.get("category") or "unknown"),
            "status": status,
            "status_color": _CHAIN_STATUS_COLORS.get(status, _CHAIN_STATUS_COLORS["unknown"]),
            "w": _CHAIN_NODE_W,
            "h": _CHAIN_NODE_H,
            "created_at_utc": row.get("created_at_utc") or row.get("collected_at_utc") or "",
            "detail_anchor": _artifact_anchor(aid, index, "artifact-detail"),
            "parent_ids": [
                str(parent).strip()
                for parent in (row.get("parent_artifact_ids") or [])
                if str(parent).strip()
            ],
            "parents": [],
            "children": [],
            "depth": 0,
            "row": 0,
            "x": 0,
            "y": 0,
            "is_root": False,
            "hidden_parent": False,
            #: How many of the node's parents exist but fell outside the cap. The
            #: boolean above says "at least one"; this says how many, so the
            #: rendered marker can name the count rather than only the fact.
            "hidden_parent_count": 0,
            "on_custody_link": False,
            "status_line": "",
            "title": "",
        }

    total = len(nodes)
    selected = list(nodes)[:_CHAIN_MAX_NODES]
    hidden_count = max(total - _CHAIN_MAX_NODES, 0)
    present = set(selected)

    # Resolve dependency edges within the (possibly capped) selection.
    for aid in selected:
        node = nodes[aid]
        for parent_id in node["parent_ids"]:
            if parent_id in present:
                node["parents"].append(parent_id)
                nodes[parent_id]["children"].append(aid)
            else:
                # The parent exists but fell outside the cap. Saying so keeps the
                # node from being drawn as a dependency-free origin; the count is
                # what the template shows, because "not a root" alone leaves the
                # node looking like one whose parents were never registered.
                node["hidden_parent"] = True
                node["hidden_parent_count"] += 1

    # Depth = longest dependency path from the roots (cycle-safe relaxation).
    worklist = list(selected)
    guard = len(selected) + 1
    while worklist and guard > 0:
        guard -= 1
        remaining: list[str] = []
        for aid in worklist:
            node = nodes[aid]
            parent_depths = [nodes[parent]["depth"] for parent in node["parents"]]
            depth = 1 + max(parent_depths) if parent_depths else 0
            if depth != node["depth"]:
                node["depth"] = depth
                remaining.append(aid)
        worklist = remaining

    # Row assignment: layer order first, then collection time, for stability.
    ordered = sorted(
        selected, key=lambda aid: (nodes[aid]["depth"], nodes[aid]["created_at_utc"], aid)
    )
    for row_index, aid in enumerate(ordered):
        nodes[aid]["row"] = row_index

    max_depth = max((nodes[aid]["depth"] for aid in selected), default=0)
    width = round(_CHAIN_PAD * 2 + (max_depth + 1) * _CHAIN_NODE_W + max_depth * _CHAIN_H_GAP)
    height = round(
        _CHAIN_PAD * 2 + len(selected) * _CHAIN_NODE_H + (len(selected) - 1) * _CHAIN_V_GAP
    )
    for aid in selected:
        node = nodes[aid]
        node["x"] = _CHAIN_PAD + node["depth"] * (_CHAIN_NODE_W + _CHAIN_H_GAP)
        node["y"] = _CHAIN_PAD + node["row"] * (_CHAIN_NODE_H + _CHAIN_V_GAP)
        node["is_root"] = not node["parents"] and not node["hidden_parent"]
        node["status_line"] = _truncate(f"{node['status']} · {node['category']}", 34)

    # Custody chain: registration order restricted to rendered nodes. An edge
    # is a custody link when its child is the immediate successor of its
    # parent in that sequence (the hash chain steps through evidence order).
    chain_order = [aid for aid in nodes if aid in present]
    chain_rank = {aid: rank for rank, aid in enumerate(chain_order)}
    edges: list[dict[str, Any]] = []
    custody_edge_count = 0
    for aid in selected:
        node = nodes[aid]
        for parent_id in node["parents"]:
            parent = nodes[parent_id]
            on_chain = chain_rank.get(aid) == chain_rank.get(parent_id, -1) + 1
            if on_chain:
                custody_edge_count += 1
                node["on_custody_link"] = True
                parent["on_custody_link"] = True
            mid_x = (parent["x"] + _CHAIN_NODE_W + node["x"]) / 2
            edges.append(
                {
                    "parent_id": parent_id,
                    "child_id": aid,
                    "d": (
                        f"M {parent['x'] + _CHAIN_NODE_W} {parent['y'] + _CHAIN_NODE_H / 2} "
                        f"H {round(mid_x, 1)} V {node['y'] + _CHAIN_NODE_H / 2} "
                        f"H {node['x']}"
                    ),
                    "on_chain": on_chain,
                    "title": (
                        f"{parent_id} → {aid} · custody chain link"
                        if on_chain
                        else f"{parent_id} → {aid} · parent dependency"
                    ),
                }
            )

    hidden_parent_edges = sum(nodes[aid]["hidden_parent_count"] for aid in selected)
    for aid in selected:
        node = nodes[aid]
        node["title"] = (
            f"{node['id']} · {node['category']} · {node['status']}"
            + (" · on custody chain path" if node["on_custody_link"] else "")
            + (
                f" · {node['hidden_parent_count']} parent outside the cap (not shown)"
                if node["hidden_parent_count"]
                else ""
            )
        )

    custody = (integrity or {}).get("custody_chain") or {}
    verification = custody.get("verification") or {}
    chain_head = custody.get("chain_head_sha256") or ""
    # The badge is a statement about the evidence, so it follows the
    # inventory-derived verdict (`summary.custody_chain_status`). The entry-hash
    # verdict only proves the generated log is internally consistent and used to
    # render "verified" over a modified artifact (SCAN_REPORT_Dfs_20261020.md,
    # F-1); it remains the fallback when no summary is present.
    chain_status = str(
        ((integrity or {}).get("summary") or {}).get("custody_chain_status")
        or verification.get("status")
        or "unknown"
    )
    # The record verdict answers a different question from the custody badge — whether
    # the case's own audit trail still verifies — and used to be computed and then
    # dropped here, so a broken trail rendered as "verified" (scan F-2).
    record_status = str(
        ((integrity or {}).get("summary") or {}).get("case_record_status") or "unknown"
    )

    return {
        "empty": False,
        "nodes": [nodes[aid] for aid in selected],
        "edges": edges,
        "width": width,
        "height": height,
        "node_count": len(selected),
        "edge_count": len(edges),
        "custody_edge_count": custody_edge_count,
        "hidden_count": hidden_count,
        "hidden_parent_edges": hidden_parent_edges,
        "chain_path": chain_order,
        "chain_status": chain_status,
        "record_status": record_status,
        "chain_head_short": _truncate(str(chain_head), 16) if chain_head else "",
    }
