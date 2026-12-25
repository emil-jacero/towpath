# The tests of one piece, before its code

Write the tests that show whether this piece of the plan works, and see them fail.

- What is expected comes from the plan, the journal and, when there is one, the OpenSpec change of this piece. The product cannot tell you what is right.
- Test what others can call or see, where and how the project tests already.
- Each scenario of the change and each point of "What must hold" that the piece covers has a test. Think of what goes wrong: nothing there, twice, the wrong person.
- **They fail because the behaviour is missing,** not because a file, a name or an import is: add the smallest empty code that the design names. A test that passes already is changed, or it guards what must not break, and you say so. The older tests pass as before.
- Commit them alone, with such empty code. Do not push. Keep the failing output in `evidence/`.

Reply with what each test holds, what no test can hold, and what in the plan was unclear.
