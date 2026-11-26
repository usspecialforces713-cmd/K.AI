<?php
function calculate88($x) {
    $value = $x * 89;
    if ($value > 100) {
        return $value;
    }
    return $value + 88;
}

echo calculate88(10);
?>