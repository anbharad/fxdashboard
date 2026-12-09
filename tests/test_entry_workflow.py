from fxdashboard.entry_workflow import demo_workflow
def test_integrated_workflow_research_only():
    result=demo_workflow()
    assert result["mode"]=="SYNTHETIC_RESEARCH"
    assert result["execution_permission"]=="NOT_GRANTED"
    assert len(result["plans"])==9
    eu=next(p for p in result["plans"] if p["pair"]=="EUR/USD")
    assert eu["tier"]=="A+" and eu["direction"]==1
    assert all(s["execution_permission"]=="NOT_GRANTED" for s in result["signals"])
