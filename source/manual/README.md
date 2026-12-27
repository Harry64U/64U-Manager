# Illustrated manual sources

Run these commands from the development repository with Python 3, Beautiful Soup, ReportLab and DejaVu Sans installed.

    python3 source/manual/prepare.py
    python3 source/manual/print_guide.py
    PYTHONPATH=Development:tests python3 -B -m unittest test_illustrated_help

The first command builds the browser index from lessons.txt. Each group starts with @ and the matching Help section ID. A picture line names the local PNG followed by the left, top, width and height in the original 1600 × 737 Firefox viewport. Each numbered line gives the vertical position of the illustrated control in the original screen, followed by its explanation. A line starting with ~ supplies three connection labels. A line starting with = or ! adds a note or warning. Keep the topic order in sync with the print contents breaks.

The second command reads that index and the detailed sections in Development/js/help-manual.js. It writes the local PDF and refreshes the document and image hashes in release-files.json. Review the rendered page breaks, annotations, topic links and any magnified details before using a revised copy. No installer or release is built.

The screenshots are actual development UI captures with simulated devices and example results in an isolated Firefox profile at 120%. Replace them only with reviewed demonstration captures free of private details. All illustrations are local and the same screenshot may be used for several different control views.

## Independent manual and promotional review

After building the PDF, run `python3 source/manual/standalone.py OUTPUT_DIRECTORY` with a private directory outside the repository. Keep the landing page, browser manual and PDF together. The browser manual also embeds the PDF and illustrations for offline use. Check both Firefox zoom levels, image loading, individual search links, PDF byte equality and the download before packaging.

The controller drawings use the same vector source for Help and print. The filter illustration replays a recorded UltiSID 1 sweep at 440 Hz in 8580 Lo mode. Demonstration inputs and simulated devices illustrate controls only. The Remote Control demonstration uses a local simulated video link.

Before publication, compare each scene, caption, example and platform or licensing claim with the approved release build. Record the build identifier and evidence. Replace or omit anything unsupported. A demonstration cannot establish hardware performance or a successful physical operation.
