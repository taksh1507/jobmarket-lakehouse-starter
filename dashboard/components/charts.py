"""
dashboard/components/charts.py

Interactive Plotly chart builders styled for the dark navy lakehouse theme.
Includes accessible contrast, responsive layout, clear tooltips, and meaningful empty states.
"""
from pathlib import Path
import sys
from typing import Optional

# Ensure repository root is in sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import pandas as pd
# pyrefly: ignore[missing-import]
import plotly.graph_objects as go

from dashboard.config import THEME

# Base Plotly template layout
DARK_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color=THEME["text_primary"], family="sans-serif"),
    margin=dict(l=40, r=30, t=50, b=40),
    xaxis=dict(
        gridcolor="#2D3446",
        zerolinecolor="#2D3446",
        tickfont=dict(color=THEME["text_secondary"]),
    ),
    yaxis=dict(
        gridcolor="#2D3446",
        zerolinecolor="#2D3446",
        tickfont=dict(color=THEME["text_secondary"]),
    ),
    legend=dict(
        font=dict(color=THEME["text_secondary"]),
        bgcolor="rgba(0,0,0,0)",
    ),
)


def empty_chart_placeholder(title: str, message: str = "No data available matching filter.") -> go.Figure:
    """Return a styled empty chart placeholder figure."""
    fig = go.Figure()
    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text=title, font=dict(size=16, color=THEME["text_primary"])),
        annotations=[
            dict(
                text=message,
                xref="paper",
                yref="paper",
                showarrow=False,
                font=dict(size=14, color=THEME["text_muted"]),
            )
        ],
    )
    return fig


def render_hiring_trend_chart(df: pd.DataFrame) -> go.Figure:
    """Daily hiring volume line/area chart with rolling average."""
    if df.empty or "posting_date" not in df.columns:
        return empty_chart_placeholder("Daily Hiring Velocity Trend")

    sorted_df = df.sort_values(by="posting_date").copy()
    fig = go.Figure()

    # Daily volume bars / area
    fig.add_trace(
        go.Bar(
            x=sorted_df["posting_date"],
            y=sorted_df["total_postings"],
            name="Daily Postings",
            marker=dict(color="rgba(0, 229, 255, 0.45)", line=dict(color=THEME["accent_cyan"], width=1)),
            hovertemplate="<b>%{x}</b><br>Postings: %{y}<extra></extra>",
        )
    )

    # 7-day rolling average trend line if sufficient data points
    if len(sorted_df) >= 7:
        sorted_df["rolling_avg"] = sorted_df["total_postings"].rolling(window=7, min_periods=1).mean()
        fig.add_trace(
            go.Scatter(
                x=sorted_df["posting_date"],
                y=sorted_df["rolling_avg"],
                name="7-Day Rolling Avg",
                line=dict(color=THEME["accent_blue"], width=3),
                mode="lines",
                hovertemplate="7-Day Avg: %{y:.1f}<extra></extra>",
            )
        )

    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text="Daily Hiring Velocity & Trends", font=dict(size=16, color=THEME["text_primary"])),
        xaxis_title="Posting Date",
        yaxis_title="Total Job Postings",
        hovermode="x unified",
    )
    return fig


def render_top_companies_chart(df: pd.DataFrame, top_n: int = 10) -> go.Figure:
    """Horizontal bar chart of top hiring companies."""
    if df.empty or "company_name" not in df.columns:
        return empty_chart_placeholder("Top Hiring Organizations")

    top_df = df.head(top_n).iloc[::-1]  # Reverse for descending horizontal presentation

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=top_df["total_postings"],
            y=top_df["company_name"],
            orientation="h",
            marker=dict(
                color=top_df["remote_pct"] if "remote_pct" in top_df.columns else THEME["accent_cyan"],
                colorscale="Blues",
                colorbar=dict(title="Remote %", len=0.8) if "remote_pct" in top_df.columns else None,
                line=dict(color="#3B82F6", width=1),
            ),
            hovertemplate="<b>%{y}</b><br>Postings: %{x}<br>Remote Share: %{marker.color:.1f}%<extra></extra>",
        )
    )

    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text=f"Top {top_n} Hiring Organizations by Volume", font=dict(size=16, color=THEME["text_primary"])),
        xaxis_title="Active Job Postings",
        yaxis_title="",
    )
    return fig


def render_skill_demand_chart(df: pd.DataFrame, top_n: int = 15) -> go.Figure:
    """Horizontal bar chart for top in-demand technical skills."""
    if df.empty or "skill_name" not in df.columns:
        return empty_chart_placeholder("Most Demanded Technical Skills")

    top_df = df.head(top_n).iloc[::-1]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=top_df["demand_count"],
            y=top_df["skill_name"],
            orientation="h",
            marker=dict(
                color="rgba(59, 130, 246, 0.75)",
                line=dict(color=THEME["accent_cyan"], width=1.5),
            ),
            hovertemplate="<b>%{y}</b><br>Demand: %{x} jobs<br>Penetration: %{customdata:.1f}%<extra></extra>",
            customdata=top_df["job_penetration_pct"] if "job_penetration_pct" in top_df.columns else [0]*len(top_df),
        )
    )

    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text=f"Top {top_n} Technical Skills in Demand", font=dict(size=16, color=THEME["text_primary"])),
        xaxis_title="Total Job Mentions",
        yaxis_title="",
    )
    return fig


def render_remote_donut_chart(df: pd.DataFrame) -> go.Figure:
    """Donut chart for remote vs onsite workplace distribution."""
    if df.empty or "workplace_type" not in df.columns:
        return empty_chart_placeholder("Workplace Flexibility Distribution")

    colors = [THEME["accent_cyan"], THEME["accent_blue"], THEME["accent_indigo"], "#64748B"]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=df["workplace_type"],
                values=df["job_count"],
                hole=0.55,
                marker=dict(colors=colors, line=dict(color=THEME["bg_card"], width=2)),
                textinfo="label+percent",
                hovertemplate="<b>%{label}</b><br>Postings: %{value}<br>Share: %{percent}<extra></extra>",
            )
        ]
    )

    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text="Workplace Policy Adoption", font=dict(size=16, color=THEME["text_primary"])),
    )
    return fig


def render_source_distribution_chart(df: pd.DataFrame) -> go.Figure:
    """Bar chart showing posting volume and market share by API provider."""
    if df.empty or "source" not in df.columns:
        return empty_chart_placeholder("Ingestion Provider Contribution")

    sorted_df = df.sort_values(by="total_postings", ascending=False)

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=sorted_df["source"],
            y=sorted_df["total_postings"],
            marker=dict(
                color=THEME["chart_palette"][:len(sorted_df)],
                line=dict(color="#2D3446", width=1),
            ),
            hovertemplate="<b>Source: %{x}</b><br>Postings: %{y}<br>Market Share: %{customdata:.1f}%<extra></extra>",
            customdata=sorted_df["share_of_market_pct"] if "share_of_market_pct" in sorted_df.columns else [0]*len(sorted_df),
        )
    )

    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text="Job Volume by Ingestion Source", font=dict(size=16, color=THEME["text_primary"])),
        xaxis_title="API Provider Source",
        yaxis_title="Total Postings",
    )
    return fig


def render_salary_benchmarks_chart(df: pd.DataFrame, currency: Optional[str] = None) -> go.Figure:
    """Bar range chart representing minimum, median, and maximum salary bands."""
    if df.empty or "experience_level" not in df.columns:
        return empty_chart_placeholder("Salary Benchmarks by Seniority")

    fig = go.Figure()

    # Average Min
    fig.add_trace(
        go.Bar(
            name="Avg Min Salary",
            x=df["experience_level"],
            y=df["avg_salary_min"],
            marker_color="rgba(0, 229, 255, 0.6)",
            hovertemplate="%{x}<br>Min: %{y:,.0f}<extra></extra>",
        )
    )

    # Median
    fig.add_trace(
        go.Bar(
            name="Median Salary",
            x=df["experience_level"],
            y=df["median_salary"],
            marker_color="rgba(59, 130, 246, 0.8)",
            hovertemplate="%{x}<br>Median: %{y:,.0f}<extra></extra>",
        )
    )

    # Average Max
    fig.add_trace(
        go.Bar(
            name="Avg Max Salary",
            x=df["experience_level"],
            y=df["avg_salary_max"],
            marker_color="rgba(99, 102, 241, 0.9)",
            hovertemplate="%{x}<br>Max: %{y:,.0f}<extra></extra>",
        )
    )

    curr = currency or (df["currency"].iloc[0] if "currency" in df.columns and not df.empty else "USD")
    fig.update_layout(
        **DARK_LAYOUT,
        barmode="group",
        title=dict(text=f"Salary Compensation Bands ({curr})", font=dict(size=16, color=THEME["text_primary"])),
        xaxis_title="Seniority Level",
        yaxis_title=f"Annual Compensation ({curr})",
    )
    return fig


def render_seniority_distribution_chart(df: pd.DataFrame) -> go.Figure:
    """Bar chart for seniority/experience level distribution."""
    if df.empty or "experience_level" not in df.columns:
        return empty_chart_placeholder("Seniority Level Demand")

    fig = go.Figure(
        data=[
            go.Bar(
                x=df["experience_level"],
                y=df["job_count"],
                marker=dict(color=THEME["accent_blue"], line=dict(color=THEME["accent_cyan"], width=1)),
                hovertemplate="<b>%{x}</b><br>Postings: %{y}<br>Share: %{customdata:.1f}%<extra></extra>",
                customdata=df["pct_of_total"] if "pct_of_total" in df.columns else [0]*len(df),
            )
        ]
    )

    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text="Seniority Distribution in Hiring Market", font=dict(size=16, color=THEME["text_primary"])),
        xaxis_title="Experience Level",
        yaxis_title="Total Job Postings",
    )
    return fig


def render_location_chart(df: pd.DataFrame, top_n: int = 10) -> go.Figure:
    """Horizontal bar chart for top geographical hiring hubs."""
    if df.empty or "location" not in df.columns:
        return empty_chart_placeholder("Geographic Distribution")

    top_df = df.head(top_n).iloc[::-1]

    fig = go.Figure(
        data=[
            go.Bar(
                x=top_df["job_count"],
                y=top_df["location"],
                orientation="h",
                marker=dict(color="rgba(14, 165, 233, 0.8)", line=dict(color="#0284C7", width=1)),
                hovertemplate="<b>%{y}</b><br>Postings: %{x}<br>Share: %{customdata:.1f}%<extra></extra>",
                customdata=top_df["pct_of_total"] if "pct_of_total" in top_df.columns else [0]*len(top_df),
            )
        ]
    )

    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text=f"Top {top_n} Geographical Hiring Hubs", font=dict(size=16, color=THEME["text_primary"])),
        xaxis_title="Total Postings",
        yaxis_title="",
    )
    return fig


def render_data_quality_trend_chart(df: pd.DataFrame) -> go.Figure:
    """Line chart tracking pipeline data quality scores over time."""
    if df.empty or "evaluation_date" not in df.columns:
        return empty_chart_placeholder("Pipeline Data Quality Trend")

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["evaluation_date"],
            y=df["quality_score"],
            mode="lines+markers",
            name="Quality Score",
            line=dict(color=THEME["status_fresh"], width=3),
            marker=dict(size=8, color=THEME["status_fresh"]),
            hovertemplate="Date: %{x}<br>Score: %{y:.1f}%<extra></extra>",
        )
    )

    # Reference line for 75% Quality Threshold
    fig.add_hline(
        y=75.0,
        line_dash="dash",
        line_color="#EF4444",
        annotation_text="Quality Gate Pass Cutoff (75%)",
        annotation_position="bottom right",
    )

    fig.update_layout(
        **DARK_LAYOUT,
        title=dict(text="Historical Data Quality Score Trends", font=dict(size=16, color=THEME["text_primary"])),
        xaxis_title="Evaluation Date",
        yaxis_title="Quality Score (%)",
    )
    fig.update_yaxes(range=[0, 105])
    return fig


def render_source_reliability_chart(df: pd.DataFrame) -> go.Figure:
    """Grouped bar chart for uptime and execution latency across providers."""
    if df.empty or "source" not in df.columns:
        return empty_chart_placeholder("Source Reliability & Ingestion Latency")

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=df["source"],
            y=df["uptime_pct"],
            name="Uptime (%)",
            marker_color=THEME["status_fresh"],
            hovertemplate="Source: %{x}<br>Uptime: %{y:.1f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=df["source"],
            y=df["avg_duration_seconds"],
            name="Avg Latency (s)",
            marker_color=THEME["accent_cyan"],
            hovertemplate="Source: %{x}<br>Avg Duration: %{y:.2f}s<extra></extra>",
        )
    )

    fig.update_layout(
        **DARK_LAYOUT,
        barmode="group",
        title=dict(text="Provider Ingestion Reliability & Latency", font=dict(size=16, color=THEME["text_primary"])),
        xaxis_title="API Provider",
        yaxis_title="Metric Value",
    )
    return fig

