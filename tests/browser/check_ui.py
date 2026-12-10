"""Synthetic full-stack browser checks with isolated, disposable servers."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

import httpx
from playwright.sync_api import sync_playwright, expect


ROOT=Path(__file__).resolve().parents[2]


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        return s.getsockname()[1]


def ready(url,process):
    for _ in range(120):
        if process.poll() is not None:raise RuntimeError("Test server exited")
        try:
            if httpx.get(url,timeout=1,trust_env=False).status_code==200:return
        except httpx.HTTPError:pass
        time.sleep(.1)
    raise RuntimeError("Test server did not become ready")


def main():
    checks=[];errors=[];console_errors=[];processes=[]
    output=ROOT/"runtime"/"reports"/"browser";output.mkdir(parents=True,exist_ok=True)
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="bookbridge-browser-") as data:
        model_port,app_port=port(),port()
        env={**os.environ,"BOOKBRIDGE_MODEL_URL":f"http://127.0.0.1:{model_port}/v1","BOOKBRIDGE_MODEL":"synthetic-test-model","BOOKBRIDGE_DATA_DIR":data,"LANGSMITH_TRACING":"false"}
        model=subprocess.Popen([sys.executable,"-m","uvicorn","mock_inference:app","--app-dir",str(ROOT/"tests/browser"),"--port",str(model_port)],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);processes.append(model)
        app_cmd=[sys.executable,"-m","uvicorn","bookbridge.app:create_app","--factory","--port",str(app_port)]
        app=subprocess.Popen(app_cmd,cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);processes.append(app)
        base=f"http://127.0.0.1:{app_port}"
        try:
            ready(f"http://127.0.0.1:{model_port}/v1/models",model);ready(base+"/",app)
            with sync_playwright() as p:
                browser=p.chromium.launch()
                page=browser.new_page(viewport={"width":1440,"height":1100},device_scale_factor=1)
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.on("console",lambda m:console_errors.append(m.text) if m.type=="error" else None)
                page.goto(base);expect(page.locator("#service-status")).to_have_text("可以开始翻译")
                page.screenshot(path=str(output/"ui-desktop.png"),full_page=True)
                checks.append("desktop page renders with ready model")
                for selector in ["#chunk-size", "#preview-button", "#job-usage", "#events", "#export-json", "#export-calls"]:
                    assert page.locator(selector).count()==0,selector
                assert page.locator('#target option').count()==1
                assert not page.locator('#glossary-options').evaluate('(element)=>element.open')
                checks.append("product screen omits debugging controls, telemetry and unverified language")
                text=(ROOT/"examples/chinese_book.txt").read_text()
                page.locator("#title").fill("浏览器流程：星河")
                page.locator("#source").fill(text)
                page.locator("#glossary-options summary").click()
                page.locator("#glossary").fill("林舟 = Lin Zhou\n青石镇 = Qingshi Town\n星河号 = Star River")
                checks.append("paste and optional glossary input")
                page.locator("#start-button").click();expect(page.locator("#job-view")).to_be_visible()
                expect(page.locator("#job-status")).to_have_text("翻译完成",timeout=45000)
                expect(page.locator("#translation-output")).to_contain_text("Lin Zhou")
                checks.append("job executes through real HTTP adapter and LangGraph with synthetic inference")
                body=page.locator('main').inner_text()
                for term in ['Token','tokens','JSON','模型调用','分块','待实测','次生成','原文位置']:
                    assert term not in body,term
                checks.append("reading view presents translation without raw diagnostic text")
                page.reload();expect(page.locator("#job-title")).to_have_text("浏览器流程：星河")
                expect(page.locator("#translation-output")).to_contain_text("Lin Zhou")
                checks.append("page reload restores selected job and persisted translation")
                page.locator("#edit-button").click();page.locator("#translation-editor").fill("A carefully reviewed English translation.")
                page.locator("#save-edit").click();expect(page.locator("#translation-output")).to_have_text("A carefully reviewed English translation.")
                checks.append("manual translation edit persists")
                with page.expect_download() as download_info:page.locator("#export-bilingual").click()
                download=download_info.value;download.save_as(str(output/"browser-bilingual.md"))
                assert "A carefully reviewed English translation." in (output/"browser-bilingual.md").read_text()
                checks.append("bilingual download contains edited artifact")
                page.screenshot(path=str(output/"ui-job.png"),full_page=True)
                job_id=page.evaluate("localStorage.getItem('bookbridge-job')")
                page.locator('#archive-job').click();expect(page.locator('#create-view')).to_be_visible()
                expect(page.locator('#history')).not_to_contain_text('浏览器流程：星河')
                page.locator('#archive-toggle').click()
                page.locator('#history').get_by_role('button',name='浏览器流程：星河',exact=False).click()
                expect(page.locator('#job-status')).to_have_text('已归档')
                page.reload();expect(page.locator('#create-view')).to_be_visible()
                assert page.evaluate("localStorage.getItem('bookbridge-job')") is None
                page.locator('#archive-toggle').click()
                page.locator('#history').get_by_role('button',name='浏览器流程：星河',exact=False).click()
                page.locator('#archive-job').click()
                expect(page.locator('#job-status')).to_have_text('翻译完成')
                expect(page.locator('#translation-output')).to_have_text('A carefully reviewed English translation.')
                checks.append('archive hides history without losing edits; archived stale selection resets; restore works')
                mobile=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1,is_mobile=True,has_touch=True)
                mobile.goto(base);expect(mobile.locator("#create-view")).to_be_visible()
                assert mobile.evaluate("document.documentElement.scrollWidth <= innerWidth"),"mobile horizontal overflow"
                mobile.screenshot(path=str(output/"ui-mobile.png"),full_page=True)
                checks.append("390px mobile layout has no horizontal overflow")
                page.locator("#new-job").click();page.locator("#upload-tab").click()
                page.locator("#file").set_input_files({"name":"上传测试.txt","mimeType":"text/plain","buffer":"中文测试文字。".encode("utf-8")})
                page.locator("#title").fill("上传测试")
                page.locator("#start-button").click();expect(page.locator("#job-title")).to_have_text("上传测试")
                expect(page.locator("#job-status")).to_have_text("翻译完成",timeout=30000)
                checks.append("TXT upload creates and completes a job")
                app.terminate();app.wait(timeout=15)
                app=subprocess.Popen(app_cmd,cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);processes.append(app)
                ready(base+"/",app);page.reload();expect(page.locator("#job-title")).to_have_text("上传测试")
                expect(page.locator("#job-status")).to_have_text("翻译完成")
                checks.append("server restart retains jobs and artifacts")
                page.context.set_offline(True)
                expect(page.locator("#notice")).to_contain_text("连接暂时中断",timeout=12000)
                page.context.set_offline(False)
                expect(page.locator("#notice")).to_be_hidden(timeout=12000)
                checks.append("temporary network loss reconnects and clears stale connection notice")
                page.on("dialog",lambda d:d.accept());page.locator("#delete-job").click();expect(page.locator("#create-view")).to_be_visible()
                checks.append("terminal job deletion")
                page.evaluate("localStorage.setItem('bookbridge-job','deleted-job-id')")
                page.reload();expect(page.locator("#create-view")).to_be_visible(timeout=12000)
                assert page.evaluate("localStorage.getItem('bookbridge-job')") is None
                checks.append("deleted job reference recovers to a usable new-draft screen")
                assert not errors,errors
                # Browser may emit a harmless missing favicon; all app JS errors fail.
                checks.append("no browser JavaScript exceptions")
                browser.close()
        finally:
            for process in reversed(processes):
                if process.poll() is None:
                    process.terminate()
                    try:process.wait(timeout=15)
                    except subprocess.TimeoutExpired:process.kill();process.wait()
            (output/"browser-results.json").write_text(json.dumps({"kind":"synthetic_browser_integration","at":datetime.now(timezone.utc).isoformat(),"elapsed_seconds":round(time.monotonic()-start,3),"checks":checks,"javascript_errors":errors,"console_errors":console_errors,"translation_quality":"not_measured","inference":"synthetic loopback fixture; no GPU"},ensure_ascii=False,indent=2))
    print(json.dumps({"checks_passed":len(checks),"javascript_errors":errors},ensure_ascii=False))


if __name__=="__main__":main()
