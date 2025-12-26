"""
Analytics Service - Pandas-based Data Analysis Layer
Performs trend analysis, growth calculations, aggregations, and generates insights
"""
import pandas as pd
import numpy as np
from typing import Optional
from dataclasses import dataclass
import io
import base64

from services.llm_service import llm_service

# Try to import visualization libraries
try:
    import matplotlib
    matplotlib.use('Agg')  # Non-interactive backend
    import matplotlib.pyplot as plt
    import seaborn as sns
    CHART_SUPPORT = True
except ImportError:
    CHART_SUPPORT = False


@dataclass
class AnalyticsResult:
    success: bool
    summary: Optional[dict] = None
    insights: Optional[str] = None
    chart: Optional[str] = None  # Base64 encoded image
    error: Optional[str] = None


class AnalyticsService:
    """
    Pandas-based analytics layer for business intelligence
    """
    
    def __init__(self):
        if CHART_SUPPORT:
            # Set style
            plt.style.use('seaborn-v0_8-whitegrid')
            sns.set_palette("husl")
    
    def compute_basic_stats(self, df: pd.DataFrame) -> dict:
        """Compute basic statistics for numeric columns"""
        stats = {
            "row_count": len(df),
            "column_count": len(df.columns),
            "columns": list(df.columns),
            "numeric_stats": {},
            "categorical_stats": {}
        }
        
        for col in df.columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                stats["numeric_stats"][col] = {
                    "min": float(df[col].min()) if not df[col].isna().all() else None,
                    "max": float(df[col].max()) if not df[col].isna().all() else None,
                    "mean": float(df[col].mean()) if not df[col].isna().all() else None,
                    "sum": float(df[col].sum()) if not df[col].isna().all() else None,
                    "median": float(df[col].median()) if not df[col].isna().all() else None,
                }
            else:
                unique_vals = df[col].nunique()
                stats["categorical_stats"][col] = {
                    "unique_count": int(unique_vals),
                    "top_values": df[col].value_counts().head(5).to_dict() if unique_vals <= 50 else {}
                }
        
        return stats
    
    def detect_trend(self, df: pd.DataFrame, date_col: str = None, value_col: str = None) -> dict:
        """
        Detect trend in time series data
        """
        trend_info = {
            "has_trend": False,
            "direction": None,
            "growth_percent": None,
            "periods": 0
        }
        
        if df.empty or len(df) < 2:
            return trend_info
        
        # Try to find date and value columns
        if date_col is None:
            date_cols = [c for c in df.columns if any(d in c.lower() for d in ['date', 'month', 'year', 'time', 'period'])]
            date_col = date_cols[0] if date_cols else None
        
        if value_col is None:
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            value_cols = [c for c in numeric_cols if any(v in c.lower() for v in ['total', 'amount', 'sum', 'count', 'sales', 'revenue'])]
            value_col = value_cols[0] if value_cols else (numeric_cols[0] if numeric_cols else None)
        
        if date_col is None or value_col is None:
            return trend_info
        
        try:
            # Sort by date
            df_sorted = df.sort_values(date_col)
            values = df_sorted[value_col].values
            
            if len(values) < 2:
                return trend_info
            
            # Calculate growth
            first_val = values[0]
            last_val = values[-1]
            
            if first_val != 0:
                growth_pct = ((last_val - first_val) / abs(first_val)) * 100
            else:
                growth_pct = 100 if last_val > 0 else 0
            
            trend_info["has_trend"] = True
            trend_info["direction"] = "increasing" if growth_pct > 5 else ("decreasing" if growth_pct < -5 else "stable")
            trend_info["growth_percent"] = round(growth_pct, 2)
            trend_info["periods"] = len(values)
            trend_info["first_value"] = float(first_val)
            trend_info["last_value"] = float(last_val)
            
        except Exception as e:
            trend_info["error"] = str(e)
        
        return trend_info
    
    def compute_growth_metrics(self, df: pd.DataFrame, value_col: str = None) -> dict:
        """
        Compute period-over-period growth metrics
        """
        metrics = {
            "period_changes": [],
            "average_growth": None,
            "max_growth_period": None,
            "min_growth_period": None
        }
        
        if df.empty or len(df) < 2:
            return metrics
        
        # Find value column
        if value_col is None:
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            value_cols = [c for c in numeric_cols if any(v in c.lower() for v in ['total', 'amount', 'sum', 'sales', 'revenue'])]
            value_col = value_cols[0] if value_cols else (numeric_cols[0] if numeric_cols else None)
        
        if value_col is None:
            return metrics
        
        try:
            values = df[value_col].values
            
            changes = []
            for i in range(1, len(values)):
                if values[i-1] != 0:
                    pct_change = ((values[i] - values[i-1]) / abs(values[i-1])) * 100
                else:
                    pct_change = 0
                changes.append(round(pct_change, 2))
            
            if changes:
                metrics["period_changes"] = changes
                metrics["average_growth"] = round(np.mean(changes), 2)
                metrics["max_growth"] = round(max(changes), 2)
                metrics["min_growth"] = round(min(changes), 2)
                
        except Exception as e:
            metrics["error"] = str(e)
        
        return metrics
    
    def generate_chart(
        self, 
        df: pd.DataFrame, 
        chart_type: str = "auto",
        title: str = "Data Visualization"
    ) -> Optional[str]:
        """
        Generate chart and return as base64 encoded image
        """
        if not CHART_SUPPORT or df.empty:
            return None
        
        try:
            fig, ax = plt.subplots(figsize=(10, 6))
            
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            
            # Auto-detect chart type
            if chart_type == "auto":
                if len(df) <= 10 and len(numeric_cols) == 1:
                    chart_type = "bar"
                elif len(df) > 3:
                    chart_type = "line"
                else:
                    chart_type = "bar"
            
            # Find suitable x and y columns
            non_numeric = [c for c in df.columns if c not in numeric_cols]
            x_col = non_numeric[0] if non_numeric else df.index
            y_col = numeric_cols[0] if numeric_cols else None
            
            if y_col is None:
                plt.close()
                return None
            
            x_data = df[x_col] if isinstance(x_col, str) else df.index
            y_data = df[y_col]
            
            if chart_type == "line":
                ax.plot(range(len(x_data)), y_data, marker='o', linewidth=2, markersize=6)
                ax.set_xticks(range(len(x_data)))
                ax.set_xticklabels([str(x)[:15] for x in x_data], rotation=45, ha='right')
            elif chart_type == "bar":
                colors = sns.color_palette("husl", len(x_data))
                bars = ax.bar(range(len(x_data)), y_data, color=colors)
                ax.set_xticks(range(len(x_data)))
                ax.set_xticklabels([str(x)[:15] for x in x_data], rotation=45, ha='right')
                # Add value labels
                for bar, val in zip(bars, y_data):
                    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01*max(y_data),
                           f'{val:,.0f}', ha='center', va='bottom', fontsize=9)
            elif chart_type == "pie":
                ax.pie(y_data, labels=[str(x)[:15] for x in x_data], autopct='%1.1f%%', startangle=90)
                ax.axis('equal')
            
            ax.set_title(title, fontsize=14, fontweight='bold', pad=20)
            if chart_type != "pie":
                ax.set_xlabel(str(x_col) if isinstance(x_col, str) else "Index", fontsize=11)
                ax.set_ylabel(y_col, fontsize=11)
                ax.grid(True, alpha=0.3)
            
            plt.tight_layout()
            
            # Convert to base64
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', dpi=120, bbox_inches='tight',
                       facecolor='white', edgecolor='none')
            buffer.seek(0)
            img_base64 = base64.b64encode(buffer.read()).decode('utf-8')
            plt.close()
            
            return img_base64
            
        except Exception as e:
            plt.close()
            return None
    
    def _compute_advanced_metrics(self, df: pd.DataFrame, stats: dict) -> dict:
        """
        Compute advanced business metrics for richer insights
        """
        metrics = {
            "comparisons": [],
            "rankings": [],
            "outliers": [],
            "proportions": [],
            "aggregates": {}
        }
        
        if df.empty:
            return metrics
        
        try:
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            categorical_cols = [c for c in df.columns if c not in numeric_cols]
            
            # Compute proportions if we have groupings
            if len(df) > 1 and len(categorical_cols) > 0 and len(numeric_cols) > 0:
                value_col = numeric_cols[0]
                cat_col = categorical_cols[0]
                
                total = df[value_col].sum()
                if total > 0:
                    for idx, row in df.iterrows():
                        pct = (row[value_col] / total) * 100
                        metrics["proportions"].append({
                            "category": str(row[cat_col]),
                            "value": float(row[value_col]),
                            "percentage": round(pct, 1)
                        })
            
            # Find top/bottom performers
            for col in numeric_cols[:2]:  # Limit to first 2 numeric cols
                sorted_df = df.sort_values(col, ascending=False)
                if len(sorted_df) >= 2:
                    # Get label column
                    label_col = categorical_cols[0] if categorical_cols else None
                    
                    top_idx = sorted_df.index[0]
                    bottom_idx = sorted_df.index[-1]
                    
                    top_label = str(sorted_df.loc[top_idx, label_col]) if label_col else f"Row {top_idx}"
                    bottom_label = str(sorted_df.loc[bottom_idx, label_col]) if label_col else f"Row {bottom_idx}"
                    
                    metrics["rankings"].append({
                        "metric": col,
                        "top": {"label": top_label, "value": float(sorted_df[col].iloc[0])},
                        "bottom": {"label": bottom_label, "value": float(sorted_df[col].iloc[-1])},
                        "spread": float(sorted_df[col].iloc[0] - sorted_df[col].iloc[-1])
                    })
                    
                    # Find outliers (values > 2 std from mean)
                    mean_val = df[col].mean()
                    std_val = df[col].std()
                    if std_val > 0:
                        for idx, row in df.iterrows():
                            z_score = abs((row[col] - mean_val) / std_val)
                            if z_score > 2:
                                label = str(row[label_col]) if label_col else f"Row {idx}"
                                metrics["outliers"].append({
                                    "metric": col,
                                    "label": label,
                                    "value": float(row[col]),
                                    "deviation": "above" if row[col] > mean_val else "below"
                                })
            
            # Compute comparison metrics
            if len(df) == 2 and len(numeric_cols) > 0:
                for col in numeric_cols[:2]:
                    val1, val2 = df[col].iloc[0], df[col].iloc[1]
                    if val2 != 0:
                        diff_pct = ((val1 - val2) / abs(val2)) * 100
                        label1 = str(df.iloc[0][categorical_cols[0]]) if categorical_cols else "First"
                        label2 = str(df.iloc[1][categorical_cols[0]]) if categorical_cols else "Second"
                        metrics["comparisons"].append({
                            "metric": col,
                            "item1": {"label": label1, "value": float(val1)},
                            "item2": {"label": label2, "value": float(val2)},
                            "difference": float(val1 - val2),
                            "difference_pct": round(diff_pct, 1)
                        })
            
            # Overall aggregates
            for col in numeric_cols:
                col_stats = stats.get('numeric_stats', {}).get(col, {})
                if col_stats:
                    metrics["aggregates"][col] = {
                        "total": col_stats.get('sum'),
                        "average": col_stats.get('mean'),
                        "range": f"{col_stats.get('min', 0):,.2f} to {col_stats.get('max', 0):,.2f}"
                    }
                    
        except Exception as e:
            metrics["error"] = str(e)
        
        return metrics

    async def generate_business_insight(
        self, 
        df: pd.DataFrame, 
        question: str,
        stats: dict,
        trend: dict
    ) -> str:
        """
        Generate natural language business insight using LLM
        Tailored for non-technical business users
        IMPORTANT: All insights MUST be grounded in actual data - no hallucination
        """
        if not llm_service.is_configured:
            return self._fallback_insight(df, stats, trend)
        
        # Compute advanced metrics for richer insights
        advanced = self._compute_advanced_metrics(df, stats)
        
        # Prepare comprehensive data summary for LLM - this ensures grounding
        data_preview = df.to_string() if len(df) <= 20 else df.head(10).to_string()
        
        # Build factual summary from computed stats
        factual_summary = []
        factual_summary.append(f"📊 Results: {stats.get('row_count', 0)} records found")
        
        # Add aggregates with context
        for col, col_stats in stats.get('numeric_stats', {}).items():
            if col_stats.get('sum') is not None:
                factual_summary.append(
                    f"  • {col}: Total = {col_stats['sum']:,.2f} | "
                    f"Average = {col_stats['mean']:,.2f} | "
                    f"Range: {col_stats['min']:,.2f} to {col_stats['max']:,.2f}"
                )
        
        # Add trend information
        if trend.get('has_trend'):
            direction_emoji = "📈" if trend['direction'] == 'increasing' else ("📉" if trend['direction'] == 'decreasing' else "➡️")
            factual_summary.append(
                f"{direction_emoji} Trend: {trend['direction'].title()} | "
                f"Change: {trend['growth_percent']:+.1f}% "
                f"(from {trend.get('first_value', 0):,.2f} to {trend.get('last_value', 0):,.2f})"
            )
        
        # Add rankings
        for ranking in advanced.get('rankings', [])[:2]:
            factual_summary.append(
                f"  🏆 Top {ranking['metric']}: {ranking['top']['label']} ({ranking['top']['value']:,.2f}) | "
                f"Lowest: {ranking['bottom']['label']} ({ranking['bottom']['value']:,.2f})"
            )
        
        # Add proportions for top items
        proportions = advanced.get('proportions', [])
        if proportions:
            top_3 = sorted(proportions, key=lambda x: x['percentage'], reverse=True)[:3]
            prop_text = " | ".join([f"{p['category']}: {p['percentage']:.1f}%" for p in top_3])
            factual_summary.append(f"  📊 Distribution: {prop_text}")
        
        # Add comparisons
        for comp in advanced.get('comparisons', [])[:2]:
            direction = "higher" if comp['difference'] > 0 else "lower"
            factual_summary.append(
                f"  🔄 {comp['item1']['label']} is {abs(comp['difference_pct']):.1f}% {direction} than "
                f"{comp['item2']['label']} in {comp['metric']}"
            )
        
        # Add outliers
        for outlier in advanced.get('outliers', [])[:2]:
            factual_summary.append(
                f"  ⚠️ Outlier: {outlier['label']} has unusually {outlier['deviation']} {outlier['metric']} "
                f"({outlier['value']:,.2f})"
            )
        
        prompt = f"""You are a friendly business analyst explaining data to a non-technical executive.

YOUR ROLE: Transform raw numbers into actionable business understanding.

CRITICAL RULES FOR ACCURACY:
1. ONLY use the exact numbers from the data below - never invent values
2. Every number you mention MUST appear in the statistics provided
3. If you can't verify a claim from the data, don't make it

USER'S QUESTION: {question}

ACTUAL DATA:
{data_preview}

COMPUTED METRICS (USE THESE EXACT VALUES):
{chr(10).join(factual_summary)}

RESPONSE FORMAT - Write exactly 3-4 sentences:
1. HEADLINE: Start with the most important finding (use a specific number)
2. CONTEXT: What does this mean for the business? Compare to other values if available.
3. ACTION: What should they consider doing based on this data?

WRITING STYLE:
- Avoid jargon (don't say "aggregate", "metrics", "variance")
- Use everyday language ("sales are up", "this represents", "the gap between")
- Make numbers meaningful ("that's twice as much as", "nearly half of")
- Be confident but accurate

BUSINESS INSIGHT:"""

        result = await llm_service.generate(prompt, response_format="text", temperature=0.3)
        
        if result["success"]:
            return result["content"].strip()
        return self._fallback_insight(df, stats, trend)
    
    def _fallback_insight(self, df: pd.DataFrame, stats: dict, trend: dict) -> str:
        """Generate user-friendly insight without LLM - for non-technical business users"""
        insight_parts = []
        
        row_count = stats['row_count']
        if row_count == 0:
            return "No data found matching your criteria. Try adjusting your filters or query."
        elif row_count == 1:
            insight_parts.append("Found 1 record.")
        else:
            insight_parts.append(f"Your query returned {row_count:,} records.")
        
        # Describe the main numeric findings in plain language
        if stats.get('numeric_stats'):
            for col, col_stats in list(stats['numeric_stats'].items())[:2]:
                if col_stats.get('sum') is not None:
                    total = col_stats['sum']
                    avg = col_stats['mean']
                    min_val = col_stats['min']
                    max_val = col_stats['max']
                    
                    # Make numbers more readable
                    if total >= 1000000:
                        total_str = f"${total/1000000:,.1f}M" if 'amount' in col.lower() or 'sales' in col.lower() or 'revenue' in col.lower() else f"{total/1000000:,.1f}M"
                    elif total >= 1000:
                        total_str = f"${total/1000:,.1f}K" if 'amount' in col.lower() or 'sales' in col.lower() or 'revenue' in col.lower() else f"{total/1000:,.1f}K"
                    else:
                        total_str = f"{total:,.2f}"
                    
                    # Describe the spread
                    spread = max_val - min_val
                    if spread > 0 and avg > 0:
                        spread_pct = (spread / avg) * 100
                        if spread_pct > 100:
                            spread_desc = "with significant variation between entries"
                        elif spread_pct > 50:
                            spread_desc = "with moderate variation"
                        else:
                            spread_desc = "with relatively consistent values"
                    else:
                        spread_desc = ""
                    
                    insight_parts.append(
                        f"The total {col.replace('_', ' ')} is {total_str}, "
                        f"averaging {avg:,.2f} per record{', ' + spread_desc if spread_desc else ''}."
                    )
        
        # Describe trend in business terms
        if trend.get('has_trend'):
            direction = trend['direction']
            growth = trend.get('growth_percent', 0)
            
            if direction == 'increasing':
                if growth > 50:
                    trend_desc = f"strong growth of {growth:.1f}%"
                elif growth > 20:
                    trend_desc = f"healthy growth of {growth:.1f}%"
                else:
                    trend_desc = f"modest growth of {growth:.1f}%"
            elif direction == 'decreasing':
                if abs(growth) > 50:
                    trend_desc = f"significant decline of {abs(growth):.1f}%"
                elif abs(growth) > 20:
                    trend_desc = f"notable decrease of {abs(growth):.1f}%"
                else:
                    trend_desc = f"slight decrease of {abs(growth):.1f}%"
            else:
                trend_desc = "relatively stable performance"
            
            insight_parts.append(f"The data shows {trend_desc} over the period analyzed.")
        
        return " ".join(insight_parts)
    
    async def analyze(
        self, 
        df: pd.DataFrame, 
        question: str,
        generate_chart: bool = True
    ) -> AnalyticsResult:
        """
        Full analytics pipeline: Stats -> Trend -> Chart -> Insight
        """
        if df is None or df.empty:
            return AnalyticsResult(
                success=False,
                error="No data to analyze"
            )
        
        try:
            # Compute statistics
            stats = self.compute_basic_stats(df)
            
            # Detect trend
            trend = self.detect_trend(df)
            
            # Compute growth metrics
            growth = self.compute_growth_metrics(df)
            
            # Generate chart
            chart_base64 = None
            if generate_chart and CHART_SUPPORT:
                chart_title = question[:50] + "..." if len(question) > 50 else question
                chart_base64 = self.generate_chart(df, chart_type="auto", title=chart_title)
            
            # Generate business insight
            insight = await self.generate_business_insight(df, question, stats, trend)
            
            return AnalyticsResult(
                success=True,
                summary={
                    "stats": stats,
                    "trend": trend,
                    "growth": growth,
                    "data_preview": df.head(20).to_dict(orient='records')
                },
                insights=insight,
                chart=chart_base64
            )
            
        except Exception as e:
            return AnalyticsResult(
                success=False,
                error=f"Analysis error: {str(e)}"
            )


# Singleton instance
analytics_service = AnalyticsService()
