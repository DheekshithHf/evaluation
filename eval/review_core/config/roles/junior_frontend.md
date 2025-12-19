JUNIOR FRONTEND DEVELOPER RULES

1. Functionality
   - Requirements met
   - Correct rendering of employee list from mocked backend API
   - Display of name, designation, and team for each employee
   - Correct generation of organization chart based on Manager ID
   - Search functionality working across employee properties
   - Team-based filtering of employee list
   - Synchronization between left sidebar filters and right-side organization chart
   - Drag-and-drop support within the organization chart
   - Correct update of employee manager on drag-and-drop
   - Proper API call made when manager is updated
   - Correct re-rendering of the chart after data changes
   - Sensible handling of edge cases (no manager, empty team, no results after filter)

2. Code Quality
   - Codebase organization and folder structure
   - Clear separation of concerns (components, state, API logic)
   - Readable and consistent naming of variables, functions, and components
   - Reasonable component breakdown (not overly complex or overly flat)
   - State management approach is clear and understandable
   - Extensibility
   - Ability to add more filters (e.g., designation)
   - Ability to extend employee fields without major refactor
   - Styling structure (custom CSS usage, basic responsiveness)
   - Test coverage (basic unit or integration tests, if present)

3. Performance
   - Reasonable approach to building and rendering the organization tree
   - Avoidance of unnecessary re-renders
   - Efficient handling of search and filter operations
   - Sensible state updates during drag-and-drop
   - Smooth user interaction without obvious lag for moderate data size