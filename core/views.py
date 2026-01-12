from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import models
from django.db.models import Count, Avg, Max, Min, F, Sum, Q
from .forms import EmailLoginForm, ConferenceForm, ReviewerAssignmentForm, EvaluationCriteriaForm, CriteriaAssignmentForm, CreateJudgeForm, PresentationForm
from .models import Conference, ReviewerAssignment, Evaluation, User, EvaluationCriteria, CriteriaAssignment, Presentation, PresentationJudgeAssignment
from django.views.decorators.http import require_POST

from django.views.decorators.http import require_POST

def logout_view(request):
    logout(request)
    return redirect('login')

def login_view(request):
    if request.user.is_authenticated:
        if request.user.role == 'JUDGE':
            return redirect('judge_dashboard')
        elif request.user.role == 'ORGANIZER':
            return redirect('organizer_dashboard')
        else:
            return redirect('student_results')

    if request.method == 'POST':
        form = EmailLoginForm(data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            if user.role == 'JUDGE':
                return redirect('judge_dashboard')
            elif user.role == 'ORGANIZER':
                return redirect('organizer_dashboard')
            else:
                return redirect('student_results')
    else:
        form = EmailLoginForm()

    return render(request, 'login.html', {'form': form})

@login_required
def organizer_dashboard(request):
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')
    
    conferences = Conference.objects.filter(organizer=request.user)
    
    # Get statistics for monitoring
    conference_stats = []
    total_evaluations_count = 0
    active_conferences_count = 0
    
    for conference in conferences:
        if conference.status == 'ACTIVE':
            active_conferences_count += 1
        
        total_reviewers = ReviewerAssignment.objects.filter(conference=conference).count()
        total_evaluations = Evaluation.objects.filter(conference=conference).count()
        total_evaluations_count += total_evaluations
        
        # Calculate average score using sum of individual fields
        evaluations = Evaluation.objects.filter(conference=conference)
        if evaluations.exists():
            total_scores = sum(eval.creativity + eval.technical + eval.presentation + eval.impact + eval.execution for eval in evaluations)
            avg_score = total_scores / evaluations.count()
        else:
            avg_score = 0
        
        conference_stats.append({
            'conference': conference,
            'total_reviewers': total_reviewers,
            'total_evaluations': total_evaluations,
            'avg_score': round(avg_score, 2) if avg_score else 0,
        })
    
    return render(request, 'organizer_dashboard.html', {
        'conferences': conferences,
        'conference_stats': conference_stats,
        'active_conferences_count': active_conferences_count,
        'total_evaluations_count': total_evaluations_count,
    })

@login_required
def create_conference(request):
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')

    if request.method == 'POST':
        form = ConferenceForm(request.POST)
        if form.is_valid():
            conference = form.save(commit=False)
            conference.organizer = request.user
            conference.save()

            # ✅ assign selected judges immediately
            selected_reviewers = form.cleaned_data.get('reviewers', [])
            for reviewer in selected_reviewers:
                ReviewerAssignment.objects.get_or_create(conference=conference, reviewer=reviewer)

            messages.success(request, f"Conference '{conference.name}' created successfully!")
            return redirect('organizer_dashboard')
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = ConferenceForm()

    return render(request, 'create_conference.html', {'form': form})

@login_required
def edit_conference(request, conference_id):
    """Edit existing conference"""
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')
    
    conference = get_object_or_404(Conference, id=conference_id, organizer=request.user)
    
    if request.method == 'POST':
        form = ConferenceForm(request.POST, instance=conference)
        if form.is_valid():
            form.save()
            messages.success(request, f"Conference '{conference.name}' updated successfully!")
            return redirect('organizer_dashboard')
    else:
        form = ConferenceForm(instance=conference)
    
    return render(request, 'edit_conference.html', {
        'form': form,
        'conference': conference,
    })

@login_required
def delete_conference(request, conference_id):
    """Delete existing conference"""
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')
    
    conference = get_object_or_404(Conference, id=conference_id, organizer=request.user)
    
    if request.method == 'POST':
        conference_name = conference.name
        
        # Check if there are evaluations for this conference
        evaluation_count = Evaluation.objects.filter(conference=conference).count()
        if evaluation_count > 0:
            messages.warning(request, f"Cannot delete conference '{conference_name}'. It has {evaluation_count} evaluation(s). Please remove evaluations first.")
            return redirect('organizer_dashboard')
        
        conference.delete()
        messages.success(request, f"Conference '{conference_name}' deleted successfully!")
        return redirect('organizer_dashboard')
    
    # Get related counts for warning
    reviewer_count = ReviewerAssignment.objects.filter(conference=conference).count()
    evaluation_count = Evaluation.objects.filter(conference=conference).count()
    criteria_count = EvaluationCriteria.objects.filter(conference=conference).count()
    assignment_count = CriteriaAssignment.objects.filter(conference=conference).count()
    
    return render(request, 'delete_conference.html', {
        'conference': conference,
        'reviewer_count': reviewer_count,
        'evaluation_count': evaluation_count,
        'criteria_count': criteria_count,
        'assignment_count': assignment_count,
    })

@login_required
def configure_reviewers(request, conference_id):
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')
    
    conference = get_object_or_404(Conference, id=conference_id, organizer=request.user)
    
    # Handle reviewer assignment
    if request.method == 'POST':
        form = ReviewerAssignmentForm(request.POST)
        if form.is_valid():
            selected_reviewers = form.cleaned_data['reviewers']
            # Remove existing assignments
            ReviewerAssignment.objects.filter(conference=conference).delete()
            # Create new assignments
            for reviewer in selected_reviewers:
                ReviewerAssignment.objects.create(conference=conference, reviewer=reviewer)
            messages.success(request, f"Reviewers configured for '{conference.name}' successfully!")
            return redirect('configure_reviewers', conference_id=conference_id)
    else:
        # Pre-populate with existing reviewers
        existing_reviewers = ReviewerAssignment.objects.filter(conference=conference).values_list('reviewer', flat=True)
        form = ReviewerAssignmentForm(initial={'reviewers': existing_reviewers})
    
    assigned_reviewers = ReviewerAssignment.objects.filter(conference=conference)
    available_reviewers = User.objects.filter(role='JUDGE')
    
    return render(request, 'configure_reviewers.html', {
        'conference': conference,
        'form': form,
        'assigned_reviewers': assigned_reviewers,
        'available_reviewers': available_reviewers,
    })

@login_required
def monitor_conference(request, conference_id):
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')
    
    conference = get_object_or_404(Conference, id=conference_id, organizer=request.user)
    
    # Get statistics
    reviewers = ReviewerAssignment.objects.filter(conference=conference)
    evaluations = Evaluation.objects.filter(conference=conference)
    
    # Calculate scores from individual fields
    if evaluations.exists():
        scores = [eval.creativity + eval.technical + eval.presentation + eval.impact + eval.execution for eval in evaluations]
        avg_score = sum(scores) / len(scores)
        max_score = max(scores)
        min_score = min(scores)
    else:
        avg_score = 0
        max_score = 0
        min_score = 0
    
    stats = {
        'total_reviewers': reviewers.count(),
        'total_evaluations': evaluations.count(),
        'avg_score': round(avg_score, 2),
        'max_score': max_score,
        'min_score': min_score,
    }
    
    # Get evaluations by reviewer
    evaluations_by_reviewer = []
    for reviewer in reviewers:
        reviewer_evals = evaluations.filter(judge_name=reviewer.reviewer.get_full_name() or reviewer.reviewer.username)
        if reviewer_evals.exists():
            reviewer_scores = [eval.creativity + eval.technical + eval.presentation + eval.impact + eval.execution for eval in reviewer_evals]
            reviewer_avg = sum(reviewer_scores) / len(reviewer_scores)
        else:
            reviewer_avg = 0
        evaluations_by_reviewer.append({
            'reviewer': reviewer.reviewer,
            'count': reviewer_evals.count(),
            'avg_score': round(reviewer_avg, 2),
        })
    
    return render(request, 'monitor_conference.html', {
        'conference': conference,
        'stats': stats,
        'evaluations': evaluations[:20],  # Latest 20
        'reviewers': reviewers,
        'evaluations_by_reviewer': evaluations_by_reviewer,
    })

@login_required
def judge_dashboard(request):
    return render(request, 'judge_dashboard.html')

@login_required
def student_dashboard(request):
    return render(request, 'student_results.html')

@login_required
def criteria_management(request):
    """Main page for managing evaluation criteria"""
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')
    
    # Get all criteria created by this organizer
    all_criteria = EvaluationCriteria.objects.filter(organizer=request.user).prefetch_related('assignments__judge', 'assignments__conference')
    conferences = Conference.objects.filter(organizer=request.user)
    
    # Get judge assignments for each criteria
    criteria_with_judges = []
    for criteria in all_criteria:
        # Get all assignments that include this criteria
        assignments = CriteriaAssignment.objects.filter(criteria=criteria)
        # Get unique judges across all conferences
        judges_set = set()
        judge_conferences = {}
        for assignment in assignments:
            judge = assignment.judge
            judges_set.add(judge)
            if judge.id not in judge_conferences:
                judge_conferences[judge.id] = []
            judge_conferences[judge.id].append(assignment.conference)
        
        criteria_with_judges.append({
            'criteria': criteria,
            'judges': list(judges_set),
            'judge_conferences': judge_conferences,
        })
    
    return render(request, 'criteria_management.html', {
        'criteria_with_judges': criteria_with_judges,
        'all_criteria': all_criteria,
        'conferences': conferences,
    })

@login_required
def create_criteria(request):
    """Create new evaluation criteria"""
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')
    
    if request.method == 'POST':
        form = EvaluationCriteriaForm(request.POST, organizer=request.user)
        if form.is_valid():
            criteria = form.save(commit=False)
            criteria.organizer = request.user
            criteria.save()
            messages.success(request, f"Evaluation criteria '{criteria.name}' created successfully!")
            return redirect('criteria_management')
    else:
        form = EvaluationCriteriaForm(organizer=request.user)
    
    return render(request, 'create_criteria.html', {
        'form': form,
    })

@login_required
def edit_criteria(request, criteria_id):
    """Edit existing evaluation criteria"""
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')
    
    criteria = get_object_or_404(EvaluationCriteria, id=criteria_id, organizer=request.user)
    
    if request.method == 'POST':
        form = EvaluationCriteriaForm(request.POST, instance=criteria, organizer=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f"Evaluation criteria '{criteria.name}' updated successfully!")
            return redirect('criteria_management')
    else:
        form = EvaluationCriteriaForm(instance=criteria, organizer=request.user)
    
    return render(request, 'edit_criteria.html', {
        'form': form,
        'criteria': criteria,
    })

@login_required
def delete_criteria(request, criteria_id):
    """Delete evaluation criteria"""
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')
    
    criteria = get_object_or_404(EvaluationCriteria, id=criteria_id, organizer=request.user)
    
    if request.method == 'POST':
        criteria_name = criteria.name
        criteria.delete()
        messages.success(request, f"Evaluation criteria '{criteria_name}' deleted successfully!")
        return redirect('criteria_management')
    
    return render(request, 'delete_criteria.html', {
        'criteria': criteria,
    })

@login_required
def assign_criteria(request, conference_id):
    """Assign evaluation criteria to judges for a specific conference"""
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')
    
    conference = get_object_or_404(Conference, id=conference_id, organizer=request.user)
    
    # Get all judges assigned to this conference
    reviewer_assignments = ReviewerAssignment.objects.filter(conference=conference)
    
    if request.method == 'POST':
        judge_id = request.POST.get('judge')
        if judge_id:
            judge = get_object_or_404(User, id=judge_id, role='JUDGE')
            selected_criteria_ids = request.POST.getlist('criteria')
            
            # Get or create criteria assignment
            assignment, created = CriteriaAssignment.objects.get_or_create(
                conference=conference,
                judge=judge,
                defaults={'assigned_by': request.user}
            )
            if not created:
                assignment.assigned_by = request.user
                assignment.save()
            
            # Update criteria
            assignment.criteria.set(selected_criteria_ids)
            messages.success(request, f"Criteria assigned to {judge.get_full_name() or judge.username} for '{conference.name}' successfully!")
            return redirect('assign_criteria', conference_id=conference_id)
        else:
            messages.error(request, "Please select a judge.")
    
    # Get existing assignments - create a dict mapping judge_id to list of criteria_ids
    existing_assignments = CriteriaAssignment.objects.filter(conference=conference).select_related('judge').prefetch_related('criteria')
    assignments_dict = {}
    for assignment in existing_assignments:
        assignments_dict[assignment.judge.id] = list(assignment.criteria.values_list('id', flat=True))
    
    # Get available criteria (conference-specific or general)
    available_criteria = EvaluationCriteria.objects.filter(
        Q(conference=conference) | Q(conference__isnull=True),
        organizer=request.user,
        is_active=True
    )
    
    # Prepare data for template: for each reviewer, get their assigned criteria
    reviewers_with_assignments = []
    for assignment in reviewer_assignments:
        assigned_criteria_ids = assignments_dict.get(assignment.reviewer.id, [])
        reviewers_with_assignments.append({
            'reviewer': assignment.reviewer,
            'assigned_criteria_ids': assigned_criteria_ids,
        })
    
    return render(request, 'assign_criteria.html', {
        'conference': conference,
        'reviewers_with_assignments': reviewers_with_assignments,
        'available_criteria': available_criteria,
    })

@login_required
def assign_judges_to_criteria(request, criteria_id):
    """Assign judges to use a specific evaluation criteria"""
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')
    
    criteria = get_object_or_404(EvaluationCriteria, id=criteria_id, organizer=request.user)
    
    # Get all conferences managed by this organizer
    conferences = Conference.objects.filter(organizer=request.user)
    
    # Get all judges
    all_judges = User.objects.filter(role='JUDGE')
    
    if request.method == 'POST':
        conference_ids = request.POST.getlist('conferences')
        judge_ids = request.POST.getlist('judges')
        
        if not conference_ids or not judge_ids:
            messages.error(request, "Please select at least one conference and one judge.")
        else:
            # Get or create CriteriaAssignment for each judge-conference combination
            assigned_count = 0
            for conference_id in conference_ids:
                conference = get_object_or_404(Conference, id=conference_id, organizer=request.user)
                for judge_id in judge_ids:
                    judge = get_object_or_404(User, id=judge_id, role='JUDGE')
                    
                    # Check if judge is assigned to this conference as a reviewer
                    if ReviewerAssignment.objects.filter(conference=conference, reviewer=judge).exists():
                        # Get or create CriteriaAssignment
                        assignment, created = CriteriaAssignment.objects.get_or_create(
                            conference=conference,
                            judge=judge,
                            defaults={'assigned_by': request.user}
                        )
                        if not created:
                            assignment.assigned_by = request.user
                            assignment.save()
                        
                        # Add criteria to assignment if not already present
                        if criteria not in assignment.criteria.all():
                            assignment.criteria.add(criteria)
                            assigned_count += 1
                    else:
                        messages.warning(request, f"Judge {judge.get_full_name() or judge.username} is not assigned as a reviewer for {conference.name}. Please assign them as a reviewer first.")
            
            if assigned_count > 0:
                messages.success(request, f"Successfully assigned criteria '{criteria.name}' to {assigned_count} judge-conference combination(s)!")
            return redirect('assign_judges_to_criteria', criteria_id=criteria_id)
    
    # Get existing assignments for this criteria
    existing_assignments = CriteriaAssignment.objects.filter(criteria=criteria)
    # Create a set of (conference_id, judge_id) tuples that are already assigned
    existing_assignments_set = set()
    for assignment in existing_assignments:
        existing_assignments_set.add((assignment.conference.id, assignment.judge.id))
    
    # For each conference, get the assigned reviewers and prepare data
    conferences_with_reviewers = []
    all_available_judge_ids = set()
    for conference in conferences:
        reviewers = ReviewerAssignment.objects.filter(conference=conference).select_related('reviewer')
        reviewer_list = list(reviewers.values_list('reviewer', flat=True))
        all_available_judge_ids.update(reviewer_list)
        conferences_with_reviewers.append({
            'conference': conference,
            'reviewer_count': len(reviewer_list),
            'has_reviewers': len(reviewer_list) > 0,
        })
    
    # Separate judges into available and unavailable
    available_judges = [judge for judge in all_judges if judge.id in all_available_judge_ids]
    unavailable_judges = [judge for judge in all_judges if judge.id not in all_available_judge_ids]
    
    # Check which judges are already assigned this criteria (for any selected conference)
    assigned_judge_ids = set()
    for assignment in existing_assignments:
        if assignment.conference in conferences:
            assigned_judge_ids.add(assignment.judge.id)
    
    return render(request, 'assign_judges_to_criteria.html', {
        'criteria': criteria,
        'conferences_with_reviewers': conferences_with_reviewers,
        'available_judges': available_judges,
        'unavailable_judges': unavailable_judges,
        'existing_assignments_set': existing_assignments_set,
        'assigned_judge_ids': assigned_judge_ids,
    })

# ============================
# ✅ Judge ↔ Presentation Assignment (Matrix)
# ============================

@login_required
def presentations_management(request, conference_id):
    """Create/list presentations for a conference"""
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')

    conference = get_object_or_404(Conference, id=conference_id, organizer=request.user)

    if request.method == 'POST':
        form = PresentationForm(request.POST)
        if form.is_valid():
            pres = form.save(commit=False)
            pres.conference = conference
            pres.save()
            messages.success(request, "Presentation added successfully!")
            return redirect('presentations_management', conference_id=conference_id)
    else:
        form = PresentationForm()

    presentations = Presentation.objects.filter(conference=conference).annotate(
        assigned_judges_count=Count('judge_assignments', distinct=True)
    )

    return render(request, 'presentations_management.html', {
        'conference': conference,
        'form': form,
        'presentations': presentations,
    })

@login_required
def assignment_matrix(request, conference_id):
    """Matrix: rows=presentations, cols=judges. Assign/unassign and show stats."""
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied. Organizer privileges required.")
        return redirect('login')

    conference = get_object_or_404(Conference, id=conference_id, organizer=request.user)

    # Available judges for evaluation (role=JUDGE and is_available=True)
    judges = User.objects.filter(role='JUDGE', is_available=True).order_by('first_name', 'last_name', 'username')

    presentations = Presentation.objects.filter(conference=conference).order_by('created_at')

    # Handle toggle assignment
    if request.method == 'POST':
        presentation_id = request.POST.get('presentation_id')
        judge_id = request.POST.get('judge_id')
        action = request.POST.get('action')  # 'assign' or 'unassign'

        if presentation_id and judge_id and action in {'assign', 'unassign'}:
            pres = get_object_or_404(Presentation, id=presentation_id, conference=conference)
            judge = get_object_or_404(User, id=judge_id, role='JUDGE')

            # Ensure judge is available
            if not judge.is_available:
                messages.error(request, "This judge is marked as unavailable.")
                return redirect('assignment_matrix', conference_id=conference_id)

            if action == 'assign':
                # Prevent exceeding required judges (soft rule - you can remove if you want)
                current_count = PresentationJudgeAssignment.objects.filter(presentation=pres).count()
                if current_count >= pres.required_judges:
                    messages.warning(request, f"'{pres.title}' already has the required number of judges ({pres.required_judges}).")
                else:
                    PresentationJudgeAssignment.objects.get_or_create(presentation=pres, judge=judge)
                    messages.success(request, "Judge assigned.")
            else:
                PresentationJudgeAssignment.objects.filter(presentation=pres, judge=judge).delete()
                messages.success(request, "Judge unassigned.")

        return redirect('assignment_matrix', conference_id=conference_id)

    # Build matrix lookup for template
    assigned_pairs = set(
        PresentationJudgeAssignment.objects.filter(presentation__in=presentations, judge__in=judges)
        .values_list('presentation_id', 'judge_id')
    )

    # Per-presentation counts + validation
    presentation_rows = []
    incomplete_presentations = 0
    for pres in presentations:
        count_assigned = PresentationJudgeAssignment.objects.filter(presentation=pres).count()
        is_complete = count_assigned >= pres.required_judges
        if not is_complete:
            incomplete_presentations += 1
        presentation_rows.append({
            'presentation': pres,
            'assigned_count': count_assigned,
            'required': pres.required_judges,
            'is_complete': is_complete,
        })

    # Track statistics
    total_presentations = presentations.count()
    total_judges = judges.count()
    total_assignments = PresentationJudgeAssignment.objects.filter(presentation__conference=conference).count()

    stats = {
        'total_presentations': total_presentations,
        'total_judges': total_judges,
        'total_assignments': total_assignments,
        'incomplete_presentations': incomplete_presentations,
        'all_presentations_assigned': (incomplete_presentations == 0 and total_presentations > 0),
    }

    return render(request, 'assignment_matrix.html', {
        'conference': conference,
        'judges': judges,
        'presentation_rows': presentation_rows,
        'assigned_pairs': assigned_pairs,
        'stats': stats,
    })
@login_required
def create_judge(request):
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied.")
        return redirect('login')

    if request.method == 'POST':
        form = CreateJudgeForm(request.POST, organizer=request.user)
        if form.is_valid():
            judge = form.save()

            # ✅ assign judge to selected conferences
            selected_confs = form.cleaned_data.get('conferences', [])
            for conf in selected_confs:
                ReviewerAssignment.objects.get_or_create(conference=conf, reviewer=judge)

            messages.success(request, "Judge created successfully and assigned to selected conferences!")
            return redirect('create_judge')
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = CreateJudgeForm(organizer=request.user, initial={'is_available': True})

    return render(request, 'create_judge.html', {'form': form})

@login_required
@require_POST
def delete_judge(request, judge_id):
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied.")
        return redirect('login')

    judge = get_object_or_404(User, id=judge_id, role='JUDGE')

    has_reviewer_assignments = ReviewerAssignment.objects.filter(reviewer=judge).exists()
    has_presentation_assignments = PresentationJudgeAssignment.objects.filter(judge=judge).exists()

    if has_reviewer_assignments or has_presentation_assignments:
        messages.warning(request, "Can't delete this judge because they are assigned to conferences/presentations. Unassign first.")
        return redirect('manage_judges')

    judge_email = judge.email or judge.username
    judge.delete()
    messages.success(request, f"Judge deleted: {judge_email}")
    return redirect('manage_judges')
@login_required
def manage_judges(request):
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied.")
        return redirect('login')

    judges = User.objects.filter(role='JUDGE').order_by('first_name', 'last_name', 'email')
    return render(request, 'manage_judges.html', {'judges': judges})


@login_required
@require_POST
def delete_judge(request, judge_id):
    if request.user.role != 'ORGANIZER':
        messages.error(request, "Access denied.")
        return redirect('login')

    judge = get_object_or_404(User, id=judge_id, role='JUDGE')

    # ✅ حماية: ما نحذف إذا عليه تعيينات
    if ReviewerAssignment.objects.filter(reviewer=judge).exists():
        messages.warning(request, "Can't delete this judge because they are assigned to a conference. Unassign first.")
        return redirect('manage_judges')

    if PresentationJudgeAssignment.objects.filter(judge=judge).exists():
        messages.warning(request, "Can't delete this judge because they are assigned to presentations. Unassign first.")
        return redirect('manage_judges')

    judge.delete()
    messages.success(request, "Judge deleted successfully!")
    return redirect('manage_judges')
