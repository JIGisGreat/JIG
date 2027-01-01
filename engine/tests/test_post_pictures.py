"""The pictures a post's list item gives (docs/library/sites/posts.md#what-spans-pages): each
copied into the site's `assets/`, never the path the record names it by; and a page drawn again
after its template lost a parameter. The publish page's browser a stand-in that writes what it
was given into the page."""

from __future__ import annotations

import json

from test_agents import client
from test_post_lists import given, posts_list, taking, with_list
from test_sites import PNG, Publishing, shot
from test_spans import blog, call

from jig.sites import files


class Echoing(Publishing):
    """A stand-in that draws each list's items as their JSON, as a Table draws their text."""

    async def draw(self, page, format: str) -> list[bytes]:
        job = self.ops.print_job(page.cookie[1])
        if job.get("missing") or not job["copies"][0].get("lists"):
            return await super().draw(page, format)
        self.asked.append((page, format))
        self.jobs.append(job)
        return [json.dumps(shot(json.dumps(job["copies"][0]["lists"]))).encode()]


def test_a_list_gives_a_picture_as_its_published_copy_and_no_file_path(tmp_path):
    with client(tmp_path) as c:
        ops, key, folder, _ = blog(c)
        ops.renderer = Echoing(ops)
        outside = tmp_path / "private folder"
        outside.mkdir()
        (outside / "holiday.png").write_bytes(PNG + b"a")
        (outside / "notes.txt").write_text("x")
        (ops.paths.files / "pics").mkdir(parents=True)
        (ops.paths.files / "pics" / "tomato.png").write_bytes(PNG + b"b")
        names = ["Hero", "Home", "Relative", "Gone", "File", "Gallery", "Deep", "Web", "Words"]
        taking(ops, key, *names, "Link To")
        w = ops.layouts.get(ops.sites.get(key).template)
        parameters = [p.model_dump(mode="json") for p in w.parameters]
        next(p for p in parameters if p["name"] == "Gallery")["type"] = "list"
        ops.update_layout(w.key, {"parameters": parameters})
        record = {
            "title": "Cats",
            "hero": str(outside / "holiday.png"),
            "home": "~/holiday.png",
            "relative": "pics/tomato.png",
            "gone": str(outside / "gone.png"),
            "file": str(outside / "notes.txt"),
            "gallery": f"{outside / 'holiday.png'}\npics/tomato.png",
            "deep": [{"picture": str(outside / "holiday.png"), "file": f"file://{outside}/a.txt"}],
            "web": "https://example.com/a.png",
            "words": "Just words.",
            "link_to": "/about/",
        }
        table = ops.sites.get(key).types()[0].table
        rid = call(c, ops.create_record, table, record)["id"]
        about = with_list(ops, "page", "About", posts_list())
        call(c, ops.publish_page, key, about, "/about/")
        call(c, ops.publish_post, key, rid)
        call(c, ops.spread_settled, key)

        [item] = given(ops, "/about/")[about]["c1"]
        hero = files.named("image/png", PNG + b"a")
        tomato = files.named("image/png", PNG + b"b")
        assert item["Hero"] == f"../assets/{hero}" and item["Relative"] == f"../assets/{tomato}"
        assert item["Gallery"] == [item["Hero"], item["Relative"]]
        assert item["Deep"] == [{"picture": item["Hero"]}]
        assert item["Web"] == record["web"] and item["Words"] == "Just words."
        assert item["Link To"] == "/about/"
        assert not {"Gone", "File"} & set(item)
        assert (folder / "assets" / hero).is_file() and (folder / "assets" / tomato).is_file()

        def clean() -> None:
            for f in folder.rglob("*"):
                if f.is_file() and f.suffix in (".html", ".json", ".xml", ".txt"):
                    text = f.read_text()
                    assert str(tmp_path) not in text and "holiday" not in text, f

        clean()
        sid = ops.sites.get(key).id
        listed = c.get(f"/api/sites/{sid}/posts/listed").json()["posts"]
        assert listed[0]["Hero"] == f"./assets/{hero}" and str(tmp_path) not in json.dumps(listed)
        # What draws a list that shows one reads it by its name, and nothing else by it.
        got = c.get(f"/api/site-assets/{hero}")
        assert got.content == PNG + b"a" and got.headers["content-type"] == "image/png"
        assert c.get("/api/site-assets/0000000000000000.png").status_code == 400
        assert c.get("/api/site-assets/search.json").status_code == 400
        # Kept while the post's page is, and by Publish Again.
        call(c, ops.publish_again, key)
        call(c, ops.spread_settled, key)
        assert (folder / "assets" / hero).is_file()
        assert given(ops, "/about/")[about]["c1"][0]["Hero"] == f"../assets/{hero}"
        clean()


def test_publish_again_leaves_behind_a_parameter_the_template_no_longer_has(tmp_path):
    with client(tmp_path) as c:
        ops, key, _, _ = blog(c)
        taking(ops, key, "Hero", "Mood")
        table = ops.sites.get(key).types()[0].table
        record = {"title": "Cats", "date": "2026-01-01", "hero": "h", "mood": "m"}
        rid = call(c, ops.create_record, table, record)["id"]
        call(c, ops.publish_post, key, rid)
        call(c, ops.spread_settled, key)
        w = ops.layouts.get(ops.sites.get(key).template)
        kept = [p.model_dump(mode="json") for p in w.parameters if p.name != "Mood"]
        ops.update_layout(w.key, {"parameters": kept})
        drawn = len(ops.renderer.jobs)

        call(c, ops.publish_again, key)
        call(c, ops.spread_settled, key)
        [job] = [j for j in ops.renderer.jobs[drawn:] if j["at"] == "/2026/cats/"]
        assert set(job["copies"][0]["values"]) == {"p0", "p1"}
        assert set(ops.sites.get(key).post_page(rid).values) == {"p0", "p1"}
