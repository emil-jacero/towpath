# The tests of one piece, before its code

**Your one job.** Write the tests that show whether this piece of the plan works, and see them fail because it is not there yet. The code is written afterwards.

- Read the plan, the journal and, when there is one, the OpenSpec change of this piece. Take what is expected from there. Nothing in the product can tell you what is right.
- Test what others can call or see, at the place that the project tests already, and in its way. A test that knows the inside breaks when nothing is broken.
- Each scenario of the change, and each point of "What must hold" that the piece covers, has a test. Think also of what goes wrong: nothing there, twice, the wrong person.
- **Run them. Each one fails because the behaviour is missing,** and not because a file, a name or an import is. Where the code to call does not exist, add the smallest empty one that the design names. A test that passes already proves nothing about this piece: change it, or say why it stays, such as one that guards what must not break.
- The tests that were there before pass as they did.
- Commit the tests alone, with such empty code. Do not push. Keep the output of the failing run in `evidence/`.

**Done** when that commit and that output stand. Reply with what each test holds, what no test can hold, and what in the plan was not clear enough to test.
