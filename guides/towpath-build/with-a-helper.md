# Build, when a helper builds

You talk with the person, and the helper does the work. Only one helper builds at a time.

1. **Start it** with the Agent tool, as the type `towpath-worker`, with the model and effort that `repo.py settings --phase build` named, and exactly this text. Say nothing about what you expect:

   ```text
   Your job is the steps 2 to 4 of SKILLS_FOLDER/towpath-build/SKILL.md. You build yourself, and start no helper.
   - Project: <its folder>
   - Thread folder: <its folder>
   - Piece: <the number and name of its one piece. Or: all pieces>
   ```

   With one piece for each helper, it also says: `Write what you did into reports/build.md, set Next in the journal, and end.`
2. **Before each piece,** do yourself what must be there first: the OpenSpec change, when `repo.py` named that page, and the helper that writes the tests. The one that builds waits for both.
3. **When it asks something,** pass the question on to the person as it stands, and the answer to the same helper. When that one is gone, a new one goes on from the files.
4. **When it is done, look for yourself:** each of its pieces is committed and proved, nothing is left uncommitted, and the report stands. Only then start the next one.

After the last piece, go on with step 5 of [Build](SKILL.md).
