# Embedding the dashboard in another page

The dashboard can be shown inside another site, for example a Squarespace
page on www.resistancedb.org, in an iframe. When it is embedded it sends its
height to the page around it (`web/src/lib/embed.ts`), so the page can make the
frame exactly as tall as the dashboard: no scrollbar inside the frame, and the
page scrolls as one.

Paste this into a **Code block** on the page (in Squarespace: Edit, add a
block, Code; leave "Display source" off). JavaScript in Code blocks needs a
Squarespace plan that allows it (Core or higher).

```html
<iframe id="resistancedb-dashboard" src="https://dashboard.resistancedb.org/"
  title="ResistanceDB Dashboard" style="width:100%;height:1200px;border:0;display:block"
  loading="lazy"></iframe>
<script>
  window.addEventListener('message', function (e) {
    if (e.origin !== 'https://dashboard.resistancedb.org') return;
    if (!e.data || e.data.type !== 'resistancedb:height') return;
    document.getElementById('resistancedb-dashboard').style.height = e.data.height + 'px';
  });
</script>
```

When embedded, the dashboard hides its own copy of the www.resistancedb.org
menu and footer (`SiteBar`, `SiteFooter`), since the page around it has them.

The 1200px is only the height before the dashboard reports its own. Without
the script (a plan that does not run JavaScript) the frame keeps that fixed
height and scrolls inside.

To open the dashboard at a tab or drug, add the link's query to `src`, for
example `https://dashboard.resistancedb.org/?tab=resistance`.
