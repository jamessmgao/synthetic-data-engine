"""URL shortener with click analytics and campaign budget optimizer."""

import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, request, jsonify
import models
import optimizer
import reporter

app = Flask(__name__)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/api/campaigns", methods=["POST"])
def api_create_campaign():
    data = request.get_json()
    name = data["name"]
    max_units = data["max_units"]
    click_sched = [(s["units"], s["clicks"]) for s in data["click_schedule"]]
    code = data.get("code")
    result = models.create_campaign(name, max_units, click_sched, code)
    return jsonify({"code": result}), 201


@app.route("/api/campaigns", methods=["GET"])
def api_list_campaigns():
    campaigns = models.get_all_campaigns()
    return jsonify(campaigns)


@app.route("/api/optimize", methods=["POST"])
def api_optimize():
    data = request.get_json()
    budget = data["budget"]
    campaigns = models.get_all_campaigns()
    allocation = optimizer.optimize(campaigns, budget)
    total = optimizer.optimal_total(campaigns, budget)
    return jsonify({"allocation": allocation, "total_clicks": total})


@app.route("/api/report", methods=["POST"])
def api_report():
    data = request.get_json()
    budget = data["budget"]
    campaigns = models.get_all_campaigns()
    allocation = optimizer.optimize(campaigns, budget)
    report = reporter.generate_report(campaigns, allocation)
    formatted = reporter.format_report(report)
    return jsonify({"report": formatted, "allocation": allocation})


@app.route("/api/shorten", methods=["POST"])
def api_shorten():
    data = request.get_json()
    code = data["code"]
    target = data["target_url"]
    campaign = data.get("campaign_code")
    models.create_short_url(code, target, campaign)
    return jsonify({"short_code": code}), 201


@app.route("/api/click/<short_code>", methods=["POST"])
def api_click(short_code):
    models.record_click(short_code)
    count = models.get_clicks(short_code)
    return jsonify({"short_code": short_code, "clicks": count})


@app.route("/api/stats/<short_code>", methods=["GET"])
def api_stats(short_code):
    count = models.get_clicks(short_code)
    return jsonify({"short_code": short_code, "clicks": count})


@app.route("/api/clear", methods=["POST"])
def api_clear():
    models.clear_all()
    return jsonify({"status": "cleared"})


if __name__ == "__main__":
    models.init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
