import asyncio
import argparse
from tzofar.api import TzofarClient
from tzofar.analysis.trajectories import TrajectoryAnalyzer

async def main():
    parser = argparse.ArgumentParser(description="Tzofar Alert Trajectory Analyzer")
    parser.add_argument("--event-id", type=int, required=True, help="ID of the alert event to analyze")
    parser.add_argument("--country", type=str, default="Iran", help="Target country for the trajectory (default: Iran)")
    parser.add_argument("--spread", type=float, default=2.0, help="Uncertainty spread in degrees (default: 2.0)")
    parser.add_argument("--output", type=str, default="trajectory_map.html", help="Output HTML file path")
    args = parser.parse_args()

    client = TzofarClient()
    analyzer = TrajectoryAnalyzer(client)
    
    await analyzer.analyze_event(
        event_id=args.event_id, 
        target_country=args.country,
        spread_deg=args.spread, 
        output_map=args.output
    )

if __name__ == "__main__":
    asyncio.run(main())
